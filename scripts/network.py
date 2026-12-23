"""Start the laboratory consortium: four Besu QBFT validators in Docker, then the contract.

Safe to repeat: keys, genesis and chain stay in runtime/besu.
"""
import json
import os
import subprocess
import time
from pathlib import Path
import rlp
from eth_keys import keys
from web3 import Web3
from web3.exceptions import Web3Exception
from fedtrace.evm import DEPLOYMENT, RPC, advancing, client
from fedtrace.identity import identity
from scripts import deploy

HOME=Path('runtime/besu')
NODES=['validator-%d'%i for i in range(1,5)]


def create(home=HOME):
    """Each validator's folder: key, genesis naming the four, peers and allowlists. Never replaces a consortium."""
    if (home/NODES[-1]/'genesis.json').exists():
        return
    validators=[identity(home/n,'validator') for n in NODES]
    enodes=['enode://%s@10.77.0.%d:30303'%(keys.PrivateKey(v.key).public_key.to_bytes().hex(),11+i) for i,v in enumerate(validators)]
    for n in NODES:
        (home/n/'static-nodes.json').write_text(json.dumps(enodes))
        (home/n/'permissions_config.toml').write_text('nodes-allowlist=%s\naccounts-allowlist=%s\n'%(
            json.dumps(enodes),json.dumps([identity(home,'gateway').address])))
    genesis=json.loads(Path('network/genesis.json').read_text())
    # QBFT genesis header: vanity, validators, no vote, round 0, no seals.
    genesis['extraData']='0x'+rlp.encode([bytes(32),[bytes.fromhex(v.address[2:]) for v in validators],[],b'',[]]).hex()
    for n in NODES:
        (home/n/'genesis.json').write_text(json.dumps(genesis,indent=2))


def compose(*command):
    owner={'FEDTRACE_UID':str(os.getuid()),'FEDTRACE_GID':str(os.getgid())} if hasattr(os,'getuid') else {}
    subprocess.run(['docker','compose','-f','network/compose.yml',*command],check=True,env={**os.environ,**owner})


def ready():
    """Every validator sees the three others and its chain advances."""
    try:
        return all(n.net.peer_count==len(RPC)-1 and advancing(n) for n in (client(Web3.HTTPProvider(rpc)) for rpc in RPC))
    except (Web3Exception,OSError):
        return False


def main():
    deploy.artifact()
    create()
    compose('up','-d','--wait')
    deadline=time.time()+120
    while not ready():
        if time.time()>deadline:
            raise SystemExit('No consensus yet. Read: docker compose -f network/compose.yml logs')
        time.sleep(1)
    # Only the first time: another contract would hide every record of the current one.
    if not DEPLOYMENT.exists():
        deploy.main()
    print('Consortium ready: 4 validators, '+', '.join(RPC))


if __name__=='__main__':main()
