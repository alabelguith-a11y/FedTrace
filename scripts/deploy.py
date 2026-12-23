"""Deploy a new FedTrace contract from the gateway, the only account the validators accept."""
import argparse
import json
from web3.constants import ADDRESS_ZERO
from fedtrace.evm import ARTIFACT,DEPLOYMENT,RPC,EvmLedger
from fedtrace.identity import identity


def artifact():
    if not ARTIFACT.exists():
        raise SystemExit('Contract not compiled. Run: cd contracts; npm ci; npm run compile')
    return json.loads(ARTIFACT.read_text())


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--rpc',nargs='+',default=RPC)
    args=parser.parse_args()
    contract=artifact()
    gateway=identity(DEPLOYMENT.parent,'gateway')
    ledger=EvmLedger(args.rpc,ADDRESS_ZERO,gateway.key,{})
    receipt=ledger.transact(ledger.w3.eth.contract(abi=contract['abi'],bytecode=contract['bytecode']).constructor())
    DEPLOYMENT.touch(0o600)
    DEPLOYMENT.write_text(json.dumps({'rpc':args.rpc,'address':receipt.contractAddress,'key':gateway.key.hex(),'deployment_tx':receipt.transactionHash.hex()},indent=2))
    print('Contract deployed: '+receipt.contractAddress+'; credentials saved outside source control.')


if __name__=='__main__': main()
