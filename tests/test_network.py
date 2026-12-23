"""Consortium material: keys, genesis, allowlists. Consensus itself is exercised by scripts.scenarios."""
import json
import rlp
from fedtrace.identity import identity
from scripts.network import NODES, create


def test_four_validators_trust_only_each_other_and_the_gateway(tmp_path):
    create(tmp_path)
    genesis,*others=[json.loads((tmp_path/n/'genesis.json').read_text()) for n in NODES]
    assert others==[genesis]*3
    validators=rlp.decode(bytes.fromhex(genesis['extraData'][2:]))[1]
    addresses=[identity(tmp_path/n,'validator').address.lower() for n in NODES]
    assert ['0x'+v.hex() for v in validators]==addresses and len(set(addresses))==4
    for n in NODES:
        peers=json.loads((tmp_path/n/'static-nodes.json').read_text())
        rules=(tmp_path/n/'permissions_config.toml').read_text()
        assert len(set(peers))==4 and all(p in rules for p in peers)
        assert 'accounts-allowlist=["%s"]'%identity(tmp_path,'gateway').address in rules


def test_an_existing_consortium_is_never_replaced(tmp_path):
    create(tmp_path)
    rules=tmp_path/NODES[0]/'permissions_config.toml'
    rules.write_text(rules.read_text()+'# changed by its operator\n')
    before={p:p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}
    create(tmp_path)
    assert {p:p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}==before
