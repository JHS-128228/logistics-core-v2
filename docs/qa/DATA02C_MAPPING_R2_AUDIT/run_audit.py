import sys,unittest
def guard(event,args):
    if event in ('socket.connect','socket.getaddrinfo','socket.sendto'): raise RuntimeError('NETWORK_DISABLED_IN_AUDIT')
sys.addaudithook(guard)
from unittest.mock import patch
import data02_followup as f
mode=sys.argv[1]
if mode=='prior': suite=unittest.defaultTestLoader.discover(sys.argv[2],pattern='test_*independent.py')
elif mode=='new': suite=unittest.defaultTestLoader.discover(sys.argv[2],pattern='test_mapping_r2_independent.py')
else: suite=unittest.defaultTestLoader.discover('tests/unit',pattern='test_data*.py')
if mode=='locked':
    with patch.object(f,'RECOVERY_ENABLED',False): result=unittest.TextTestRunner(verbosity=2).run(suite)
else: result=unittest.TextTestRunner(verbosity=2).run(suite)
sys.exit(not result.wasSuccessful())
