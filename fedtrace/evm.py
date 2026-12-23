"""Besu QBFT adapter over JSON-RPC. Metadata semantics share the Python validator.

The contract authenticates signatures and dependencies. The gateway is trusted
to bind structured fields to canonical JSON. A QBFT block is final once mined,
so one successful receipt is a confirmation.
"""
import json
import os
import time
from contextlib import contextmanager
from pathlib import Path
from web3 import Web3
from web3.exceptions import Web3Exception
from web3.middleware import ExtraDataToPOAMiddleware
from .canonical import metadata, digest
from .ledger import LedgerQueries, Unavailable, validate

RPC=['http://127.0.0.1:%d'%port for port in range(8545,8549)]  # one endpoint per validator
DEPLOYMENT=Path('runtime/besu/deployment.json')
ARTIFACT=Path('contracts/artifacts/FedTrace.json')
STALE=15  # seconds without a block; one lost validator only delays some blocks by a few seconds


@contextmanager
def reachable():
    """A node or transport failure means the ledger is unavailable, never that a record is invalid."""
    try:
        yield
    except (Web3Exception,OSError) as exc:
        raise Unavailable('ledger_unavailable') from exc


def client(provider):
    w3=Web3(provider)
    w3.middleware_onion.inject(ExtraDataToPOAMiddleware,layer=0)  # QBFT headers carry the validators' seals
    return w3


def advancing(w3):
    """Without quorum a node still answers reads: only the age of its last block shows it."""
    return time.time()-w3.eth.get_block('latest')['timestamp']<STALE


class EvmLedger(LedgerQueries):
    label = 'Blockchain Hyperledger Besu · consensus QBFT'
    anchored = {}  # contract address: its records in chain order; final, so shared between requests

    def __init__(self,rpcs,address,key,identities):
        self.providers=[Web3.HTTPProvider(rpc,request_kwargs={'timeout':10},exception_retry_configuration=None) for rpc in rpcs]
        self.w3=client(self.providers[0])
        self.account=self.w3.eth.account.from_key(key)
        abi=json.loads(ARTIFACT.read_text())['abi']
        self.contract=self.w3.eth.contract(address=Web3.to_checksum_address(address),abi=abi)
        self.identities=identities

    @classmethod
    def from_env(cls,identities):
        path=Path(os.getenv('FEDTRACE_EVM_DEPLOYMENT',DEPLOYMENT))
        config=json.loads(path.read_text()) if path.exists() else {}
        address=os.getenv('FEDTRACE_CONTRACT') or config.get('address')
        if not address or not ARTIFACT.exists():
            raise Unavailable('blockchain_not_deployed (python -m scripts.network)')
        return cls((os.getenv('FEDTRACE_RPC') or ','.join(config.get('rpc',RPC))).split(','),address,
                   os.getenv('FEDTRACE_EVM_KEY') or config['key'],identities)

    def connect(self):
        """Point the client at a validator whose chain still advances."""
        for provider in list(self.providers):
            self.w3.provider=provider
            try:
                if advancing(self.w3):
                    self.providers.sort(key=lambda p:p is not provider)
                    return
            except (Web3Exception,OSError):
                pass
        raise Unavailable('ledger_unavailable')

    def check(self):
        self.connect()
        if not self.w3.eth.get_code(self.contract.address):
            raise Unavailable('contract_unavailable')

    @reachable()
    def network(self):
        self.check()
        return {'chain_id':self.w3.eth.chain_id,'block':self.w3.eth.block_number,'contract':self.contract.address,
                'validators':self.w3.provider.make_request('qbft_getValidatorsByBlockNumber',['latest']).get('result',[]),
                'connected':self.w3.net.peer_count+1}

    def transact(self,function):
        # shortcut: one transaction per block, so a round takes about one second per clinic; send a round's contributions together if that gets slow
        try:
            self.connect()
            tx=function.build_transaction({'from':self.account.address,'nonce':self.w3.eth.get_transaction_count(self.account.address,'pending'),'chainId':self.w3.eth.chain_id})
            signed=self.account.sign_transaction(tx)
            txid=self.w3.eth.send_raw_transaction(signed.raw_transaction)
            receipt=self.w3.eth.wait_for_transaction_receipt(txid,timeout=STALE)
            if receipt.status != 1:
                raise ValueError('contract_reverted')
            return receipt
        except (Web3Exception,OSError) as exc:
            raise Unavailable('evm_submission_or_confirmation_unavailable') from exc

    @staticmethod
    def key(value):
        return bytes.fromhex(digest(value.encode())) if value else bytes(32)

    def read(self,key):
        item=self.contract.functions.get(key).call()
        if not item[4]:
            return None
        # The record names its own block: nodes refuse log searches over a long chain.
        events=self.contract.events.Anchored().get_logs(from_block=item[5],to_block=item[5],argument_filters={'id':key})
        if not events:
            raise Unavailable('confirmation_missing')
        return {'body':json.loads(bytes(item[1]).decode()),'signature':bytes(item[2]).hex(),'author':item[3],
                'receipt':{'id':events[0]['transactionHash'].hex(),'block':item[5],'confirmed':True,'adapter':'besu-qbft'}}

    @reachable()
    def get(self,record_id):
        self.check()
        return self.read(self.key(record_id))

    @reachable()
    def records(self):
        self.check()
        at=lambda i:self.read(self.contract.functions.ids(i).call())
        total=self.contract.functions.count().call()
        seen=self.anchored.get(self.contract.address,[])
        if len(seen)>total or seen and at(len(seen)-1)!=seen[-1]:
            seen=[]  # another chain now answers at this address
        self.anchored[self.contract.address]=seen=seen+[at(i) for i in range(len(seen),total)]
        return seen

    @reachable()
    def anchor(self,envelope):
        self.check()
        b=envelope['body']
        old=self.get(b['id'])
        if old:
            if {k:old[k] for k in ('body','signature','author')} != envelope:
                raise ValueError('conflicting_duplicate')
            return old['receipt']
        validate(envelope,self.identities,self.get)
        # Only the gateway can enroll demo identities, from the trusted local roster.
        author=Web3.to_checksum_address(envelope['author'])
        role=2 if b['actor']=='server' else 1
        if self.contract.functions.roles(author).call()!=role:
            self.transact(self.contract.functions.setWriter(author,role))
        refs=(b['accepted']+list(b['rejected'])) if b['kind']=='model' else []
        parent=b.get('model') if b['kind']=='decision' else b.get('parent')
        fields=(self.key(b['id']),self.key(b['key']),self.key(b['experiment']),b['round'],
                {'contribution':1,'model':2,'decision':3}[b['kind']],self.key(parent),bytes.fromhex(b['hash']),
                bytes.fromhex(b['explanation_hash']) if b['kind']=='decision' else bytes(32),[self.key(r) for r in refs])
        self.transact(self.contract.functions.anchor(fields,metadata(b),bytes.fromhex(envelope['signature'].removeprefix('0x'))))
        return self.get(b['id'])['receipt']
