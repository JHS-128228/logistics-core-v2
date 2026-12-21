import unittest
from dataclasses import FrozenInstanceError
from datetime import date, datetime
from logistics_core.identifiers import (
    IdentifierKind as K, WorkKind as W, make_account_code as account,
    make_session_code as session, make_work_code as work,
    make_execution_code as execution, make_request_code as request,
    make_attempt_code as attempt, parse_identifier as parse,
)

S = 'NV01-20261130'
P = S + '-P01'
E = P + '-E01'
R = E + '-REQ001'
A = R + '-A01'
DAY = date(2026, 11, 30)


class IdentifierTests(unittest.TestCase):
    def test_i01_account(self):
        self.assertEqual(account('NV', 1), 'NV01')
        self.assertEqual(account('CP', 2), 'CP02')

    def test_i02_session(self):
        self.assertEqual(session('NV01', DAY), S)

    def test_i03_queries(self):
        self.assertEqual([work(S, W.Q, i) for i in (1, 2, 3)],
                         [S+'-Q01', S+'-Q02', S+'-Q03'])

    def test_i04_close_types(self):
        self.assertEqual([work(S, W.P, 1), work(S, W.P, 2), work(S, W.F, 1)],
                         [P, S+'-P02', S+'-F01'])

    def test_i05_large_sequence(self):
        self.assertEqual(account('NV', 99), 'NV99')
        self.assertEqual(account('NV', 100), 'NV100')
        self.assertEqual(work(S, W.Q, 99), S+'-Q99')
        self.assertEqual(work(S, W.Q, 100), S+'-Q100')
        self.assertEqual(parse('NV100').account_no, 100)

    def test_i06_two_accounts(self):
        self.assertNotEqual(session('NV01', DAY), session('CP01', DAY))

    def test_i07_two_days(self):
        self.assertNotEqual(session('NV01', DAY), session('NV01', date(2026, 11, 29)))

    def test_i08_recovery(self):
        self.assertEqual(execution(P, 1), E)
        self.assertEqual(execution(P, 2), P+'-E02')

    def test_i09_attempts(self):
        self.assertEqual(attempt(R, 1), A)
        self.assertEqual(attempt(R, 2), R+'-A02')

    def test_i10_recovery_request_collision(self):
        first = attempt(request(execution(P, 1), 1), 1)
        second = attempt(request(execution(P, 2), 1), 1)
        self.assertEqual(first, A)
        self.assertEqual(second, P+'-E02-REQ001-A01')
        self.assertNotEqual(first, second)

    def test_i11_two_requests(self):
        self.assertEqual(request(E, 1), R)
        self.assertEqual(request(E, 2), E+'-REQ002')

    def test_i12_expansion(self):
        for f, parent, boundary, suffix in ((execution, P, 99, 'E'),
                                            (request, E, 999, 'REQ'),
                                            (attempt, R, 99, 'A')):
            for n in (boundary, boundary+1):
                with self.subTest(f=f.__name__, n=n):
                    self.assertEqual(f(parent, n), f'{parent}-{suffix}{n}')
        large = attempt(request(execution(P, 100), 1000), 100)
        self.assertEqual((parse(large).execution_no, parse(large).request_no,
                          parse(large).attempt_no), (100, 1000, 100))

    def test_i13_explicit_work_date(self):
        self.assertEqual(execution(work(session('NV01', date(2026,11,29)), W.P, 1), 2),
                         'NV01-20261129-P01-E02')

    def test_i14_valid_dates(self):
        for day, expected in ((date(2028,2,29), '20280229'), (date(1,1,1), '00010101'),
                              (date(9999,12,31), '99991231')):
            self.assertEqual(session('NV01', day), 'NV01-'+expected)
            self.assertEqual(parse('NV01-'+expected).work_date, day)

    def test_i15_invalid_dates(self):
        for day in ('20260229','20261301','00000101','20261131','20260001','20260100'):
            with self.subTest(day=day), self.assertRaisesRegex(ValueError, '^INVALID_IDENTIFIER$'):
                parse('NV01-'+day)

    def test_i16_invalid_numbers(self):
        for n in (0, -1, True, False, 1.0, '1', None):
            for f, args in ((account, ('NV',)), (work,(S,W.Q)), (execution,(P,)),
                            (request,(E,)), (attempt,(R,))):
                with self.subTest(n=n,f=f.__name__), self.assertRaisesRegex(ValueError, '^INVALID_SEQUENCE_NUMBER$'):
                    f(*args,n)

    def test_i17_noncanonical(self):
        for code in ('NV1','NV001','NV00',S+'-Q1',S+'-Q001',S+'-Q00',
                     P+'-E1',P+'-E001',E+'-REQ01',E+'-REQ0001',E+'-REQ000',R+'-A1',R+'-A001'):
            with self.subTest(code=code), self.assertRaises(ValueError): parse(code)

    def test_i18_unsafe_characters(self):
        for code in ('nv01','NV０１',' NV01','NV01 ','NV01\n','NV01\x00','NV01/','NV01\\','NV01:','NV01.','ＮＶ01','NV٠١'):
            with self.subTest(code=code), self.assertRaises(ValueError): parse(code)

    def test_i19_prefix(self):
        for prefix in ('N','NAV','nv','N1','ＮＶ','NV\n','N/',None,12):
            with self.subTest(prefix=prefix), self.assertRaises(ValueError): account(prefix,1)

    def test_i20_work_kind(self):
        for kind in ('Q','X',None,1):
            with self.subTest(kind=kind), self.assertRaises(ValueError): work(S,kind,1)
        for code in (S+'-X01',P+'-Z01'):
            with self.assertRaises(ValueError): parse(code)

    def test_i21_missing_parent(self):
        for code in (S+'-E01',P+'-REQ001',E+'-A01','NV01-P01',S+'-Q01-A01'):
            with self.subTest(code=code), self.assertRaises(ValueError): parse(code)

    def test_i22_wrong_parent(self):
        parents = ('NV01',S,P,E,R,A)
        for f, args, valid in ((session,(DAY,),0),(work,(W.Q,1),1),(execution,(1,),2),
                               (request,(1,),3),(attempt,(1,),4)):
            for i, parent in enumerate(parents):
                if i != valid:
                    with self.subTest(f=f.__name__,parent=parent), self.assertRaisesRegex(ValueError,'^INVALID_PARENT_KIND$'):
                        f(parent,*args)

    def test_i23_invalid_date_type(self):
        for day in (datetime(2026,11,30),'20261130',None,20261130):
            with self.subTest(day=day), self.assertRaises(ValueError): session('NV01',day)

    def test_i24_parse_and_rebuild(self):
        for code, kind in zip(('NV01',S,P,E,R,A), (K.ACCOUNT,K.SESSION,K.WORK,K.EXECUTION,K.REQUEST,K.ATTEMPT)):
            with self.subTest(code=code):
                parts = parse(code)
                self.assertIs(parts.kind,kind)
                self.assertEqual((parts.account_code,parts.prefix,parts.account_no),('NV01','NV',1))
                self.assertEqual(parts.work_date,DAY if kind is not K.ACCOUNT else None)
                expected = (None,None,None,None,None) if kind in (K.ACCOUNT,K.SESSION) else (W.P,1,1 if kind in (K.EXECUTION,K.REQUEST,K.ATTEMPT) else None,1 if kind in (K.REQUEST,K.ATTEMPT) else None,1 if kind is K.ATTEMPT else None)
                self.assertEqual((parts.work_kind,parts.work_no,parts.execution_no,parts.request_no,parts.attempt_no),expected)
                rebuilt = account(parts.prefix,parts.account_no)
                if parts.work_date is not None: rebuilt=session(rebuilt,parts.work_date)
                if parts.work_no is not None: rebuilt=work(rebuilt,parts.work_kind,parts.work_no)
                if parts.execution_no is not None: rebuilt=execution(rebuilt,parts.execution_no)
                if parts.request_no is not None: rebuilt=request(rebuilt,parts.request_no)
                if parts.attempt_no is not None: rebuilt=attempt(rebuilt,parts.attempt_no)
                self.assertEqual(rebuilt,code)
        with self.assertRaises(FrozenInstanceError): parse(A).attempt_no=2

    def test_i25_extra_segments(self):
        for code in (A+'-A02',A+'-',S+'--Q01',S+'-',A+'.json',None,123,b'NV01'):
            with self.subTest(code=code), self.assertRaises(ValueError): parse(code)

    def test_i26_future_channel_format_only(self):
        self.assertEqual(account('ZZ',1),'ZZ01')
        self.assertEqual(parse('ZZ01').prefix,'ZZ')

    def test_i27_deterministic(self):
        self.assertEqual([attempt(R,1) for _ in range(3)],[A,A,A])
