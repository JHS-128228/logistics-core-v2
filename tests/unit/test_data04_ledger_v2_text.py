"""Exact scalar text contract; independent reference is the original predicate."""
import hashlib
import json
import random
import unittest
from logistics_core import _ledger_v2 as ledger
from logistics_core._db_boundary import BoundaryError


def reference(value):
    return type(value) is str and not any(0xd800 <= ord(c) <= 0xdfff for c in value)


class LedgerTextTests(unittest.TestCase):
    def test_every_unicode_codepoint(self):
        for i in range(0x110000):
            if ledger._text(chr(i)) != (not 0xd800 <= i <= 0xdfff):
                self.fail(f'wrong decision U+{i:04X}')

    def test_exact_type_and_mixed_strings(self):
        class Sub(str):
            def isascii(self):
                raise AssertionError('subclass method must not be called')
        cases = ['', '\0\n\x7f', '한글\U0001f600', '\ufffe\uffff\U0010ffff',
                 '\ud800\udc00', 'A\udfffB', '\ud7ff\ue000', None, 0, True,
                 b'abc', bytearray(b'abc'), [], {}, Sub('abc'), Sub('\ud800')]
        rng = random.Random(138)
        for _ in range(1000):
            cases.append(''.join(chr(rng.randrange(0x110000)) for _ in range(rng.randrange(65))))
        for value in cases:
            self.assertIs(ledger._text(value), reference(value), repr(value))

    def test_long_values_and_surrogate_positions(self):
        for base in ('A' * 65536, '가' * 65536, '\U0001f600' * 65536):
            self.assertTrue(ledger._text(base))
            for pos in (0, len(base)//2, len(base)):
                for invalid in ('\ud800', '\udfff'):
                    self.assertFalse(ledger._text(base[:pos]+invalid+base[pos:]))

    def test_canonical_bytes_and_invalid_values(self):
        value = {'한글': ['\0', '\U0001f600', '\uffff', 42, None, True]}
        expected = json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')
        self.assertEqual(ledger._bytes(value), expected)
        self.assertEqual(ledger._hash(value), hashlib.sha256(expected).hexdigest())
        self.assertEqual(ledger._parse(expected), value)
        for invalid in ('\ud800', {'\udfff': 1}, {'key': ['\ud800\udc00']}):
            with self.assertRaises(BoundaryError):
                ledger._bytes(invalid)
        for invalid in (b'"\\ud800"', b'{"k":"\\udfff"}', b'"\xed\xa0\x80"'):
            with self.assertRaises(BoundaryError):
                ledger._parse(invalid)

    def test_typed_sql_row_rejects_surrogates(self):
        self.assertEqual(ledger._row_key('orders', ['NV01', '한글']), ('NV01', '한글'))
        with self.assertRaises(BoundaryError):
            ledger._row_key('orders', ['NV01', 'a\ud800b'])
