import os

# Unit tests run without the network; scripts.scenarios and contracts/test.mjs cover the real chain.
os.environ['FEDTRACE_LEDGER'] = 'local'
