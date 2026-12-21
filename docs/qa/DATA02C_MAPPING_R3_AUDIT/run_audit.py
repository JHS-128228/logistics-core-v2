import sys,unittest
def guard(event,args):
    if event in ('socket.connect','socket.getaddrinfo','socket.sendto','socket.gethostbyname','socket.gethostbyaddr'):
        raise RuntimeError('NETWORK_DISABLED_IN_AUDIT')
sys.addaudithook(guard)
mode=sys.argv[1]
if mode=='developer': suite=unittest.defaultTestLoader.discover('tests/unit',pattern='test_data02_mapping*.py')
elif mode=='prior': suite=unittest.defaultTestLoader.discover('audit_replay',pattern='test_*independent.py')
else: suite=unittest.defaultTestLoader.loadTestsFromNames(sys.argv[2:])
result=unittest.TextTestRunner(verbosity=2).run(suite)
sys.exit(not result.wasSuccessful())
