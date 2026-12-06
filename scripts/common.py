"""Ledger selection shared by scenarios and benchmarks (FEDTRACE_LEDGER=local|evm)."""
import os
from contextlib import contextmanager
from fedtrace.service import Service

EVM = os.getenv('FEDTRACE_LEDGER') == 'evm'
DEAD_RPC = 'http://127.0.0.1:9'


def service(home):
    s = Service(home)
    if EVM:
        from fedtrace.evm import EvmLedger
        s.ledger = s.outbox.ledger = EvmLedger.from_env(s.store.get('identities'))
    return s


@contextmanager
def offline(s):
    """Local: offline flag. EVM: a real RPC failure, the client points to a closed port."""
    if not EVM:
        flag = s.store.home/'ledger.offline'
        flag.touch()
        try:
            yield
        finally:
            flag.unlink()
        return
    from web3 import Web3
    provider, env = s.ledger.w3.provider, os.environ.get('FEDTRACE_RPC')
    s.ledger.w3.provider = Web3.HTTPProvider(DEAD_RPC, request_kwargs={'timeout': 2})
    os.environ['FEDTRACE_RPC'] = DEAD_RPC  # inherited by subprocesses such as `cli resume`
    try:
        yield
    finally:
        s.ledger.w3.provider = provider
        if env is None:
            os.environ.pop('FEDTRACE_RPC')
        else:
            os.environ['FEDTRACE_RPC'] = env
