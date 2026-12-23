"""Validator choice and record cache. The real network is exercised by scripts.validate_evm and scripts.scenarios."""
import time
from types import SimpleNamespace
import pytest
from web3.providers.base import BaseProvider
from fedtrace import evm
from fedtrace.ledger import Unavailable


class Validator(BaseProvider):
    """Its last block is `age` seconds old. None: unreachable."""
    def __init__(self,age):
        super().__init__()
        self.age=age

    def make_request(self,method,params):
        if self.age is None:raise ConnectionError(method)
        return {'jsonrpc':'2.0','id':1,'result':{'timestamp':hex(int(time.time())-self.age)}}


@pytest.fixture
def ledger(tmp_path,monkeypatch):
    (tmp_path/'FedTrace.json').write_text('{"abi":[]}')
    monkeypatch.setattr(evm,'ARTIFACT',tmp_path/'FedTrace.json')
    return evm.EvmLedger(['http://unused'],'0x'+'00'*20,'0x'+'11'*32,{})


def test_dead_and_halted_validators_are_skipped(ledger):
    dead,halted,healthy=Validator(None),Validator(evm.STALE),Validator(1)
    ledger.providers=[dead,halted,healthy]
    ledger.connect()
    assert ledger.w3.provider is healthy and ledger.providers==[healthy,dead,halted]


def test_a_chain_that_stopped_advancing_is_unavailable(ledger):
    ledger.providers=[Validator(None),Validator(evm.STALE)]
    for query in (ledger.connect,ledger.records,ledger.network,lambda:ledger.get('any')):
        with pytest.raises(Unavailable):query()


def test_records_are_read_once_unless_the_network_was_recreated(ledger,monkeypatch):
    chain,reads=['a','b'],[]
    call=lambda value:SimpleNamespace(call=lambda:value)
    ledger.contract=SimpleNamespace(address='0xtest',functions=SimpleNamespace(count=lambda:call(len(chain)),ids=call))
    monkeypatch.setattr(ledger,'check',lambda:None)
    monkeypatch.setattr(ledger,'read',lambda i:reads.append(i) or chain[i])
    assert ledger.records()==['a','b'] and reads==[0,1]
    chain.append('c');reads.clear()
    assert ledger.records()==['a','b','c'] and reads==[1,2]
    for recreated in (['x','y','z','w'],['v']):
        chain[:]=recreated
        assert ledger.records()==recreated
