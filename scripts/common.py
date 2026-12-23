"""Ledger outage shared by scenarios and benchmarks, on the chain or the simulator (FEDTRACE_LEDGER=local)."""
import os
from contextlib import contextmanager

EVM = os.getenv('FEDTRACE_LEDGER') != 'local'
DEAD_RPC = 'http://127.0.0.1:9'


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
    providers, env = s.ledger.providers, os.environ.get('FEDTRACE_RPC')
    s.ledger.providers = [Web3.HTTPProvider(DEAD_RPC, exception_retry_configuration=None)]
    os.environ['FEDTRACE_RPC'] = DEAD_RPC  # inherited by subprocesses such as `cli resume`
    try:
        yield
    finally:
        s.ledger.providers = providers
        if env is None:
            os.environ.pop('FEDTRACE_RPC')
        else:
            os.environ['FEDTRACE_RPC'] = env
