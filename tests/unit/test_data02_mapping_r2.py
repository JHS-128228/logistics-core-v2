"""F17 regression: synthetic detail echoes only, no live reads."""
from copy import deepcopy
from itertools import permutations
import json
import unittest

import data02_mapping_probe as m
from test_data02_mapping_probe import MASTER, sources


class MappingR2Tests(unittest.TestCase):
    routes = {'n_origin': (3, 'originProduct', 'originProductNo', 11),
              'n_channel': (4, 'originProduct', 'originProductNo', 11),
              'n_group': (5, 'groupProduct', 'groupProductNo', 12)}

    def inputs(self, route):
        all_rows = deepcopy(sources())
        index, root, field, value = self.routes[route]
        detail = all_rows[index]
        base = [all_rows[2], all_rows[-1]]  # list relationship + order
        return base, detail, root, field, value

    def assert_excluded(self, route, base, detail):
        expected = m.summarize(MASTER, base, {})
        expected['detail_context_unverified'][route] += 1
        # No positive match, absence evidence, catalog count or multiplicity
        # may come from an invalid echo. Compare the entire aggregate.
        self.assertEqual(m.summarize(MASTER, [*base, detail], {}), expected)

    def test_optional_echo_absent_and_valid_equal(self):
        for route in self.routes:
            base, detail, root, field, value = self.inputs(route)
            expected = m.summarize(MASTER, [*base, detail], {})
            self.assertEqual(expected['detail_context_unverified'][route], 0)
            key = 'naver_group_member' if route == 'n_group' else 'naver_origin_product'
            self.assertEqual(expected['relation_multiplicity'][key]['distinct_pairs'], 1)
            for echo in (value, str(value)):
                with self.subTest(route=route, echo=echo):
                    detail[2][root][field] = echo
                    self.assertEqual(m.summarize(MASTER, [*base, detail], {}), expected)

    def test_explicit_malformed_echo_all_routes(self):
        for route in self.routes:
            for echo in ('invalid-id', '', ' 11 ', 0, -1, 11.0, True, False, [], {}, None):
                with self.subTest(route=route, echo=echo):
                    base, detail, root, field, _ = self.inputs(route)
                    detail[2][root][field] = echo
                    self.assert_excluded(route, base, detail)

    def test_valid_but_wrong_echo_all_routes(self):
        for route in self.routes:
            base, detail, root, field, _ = self.inputs(route)
            for echo in (999, '999'):
                with self.subTest(route=route, echo=echo):
                    detail[2][root][field] = echo
                    self.assert_excluded(route, base, detail)

    def test_rejected_echo_does_not_create_absence_evidence(self):
        for route in self.routes:
            base, detail, root, field, _ = self.inputs(route)
            order = base[-1][2]['data'][0]['productOrder']
            if route == 'n_group':
                detail[2][root]['specificProducts'] = []
                key = 'naver_order_group_context'
            else:
                detail[2][root]['detailAttribute']['optionInfo']['optionCombinations'] = []
                key = 'naver_order_option_context'
            before = m.summarize(MASTER, [*base, detail], {})
            self.assertIn('OBSERVED_DETAIL_TARGET_ABSENT', before['candidate_comparisons'][key])
            detail[2][root][field] = 'invalid-id'
            self.assert_excluded(route, base, detail)
            after = m.summarize(MASTER, [*base, detail], {})
            self.assertEqual(after['candidate_comparisons'][key], {'DETAIL_NOT_OBSERVED': 1})

    def test_mixed_valid_invalid_details_order_independent(self):
        for route in self.routes:
            base, valid, root, field, _ = self.inputs(route)
            invalid = deepcopy(valid)
            invalid[2][root][field] = 'SYNTH_PRIVATE_ECHO_3909'
            if route == 'n_group':
                invalid[2][root]['specificProducts'][0]['sellerCodeInfo']['sellerManagementCode'] = 'SYNTH_PRIVATE_CODE_731'
            else:
                invalid[2][root]['detailAttribute']['sellerCodeInfo']['sellerManagementCode'] = 'SYNTH_PRIVATE_CODE_731'
                invalid[2][root]['detailAttribute']['optionInfo']['optionCombinations'][0]['sellerManagerCode'] = 'SYNTH_PRIVATE_CODE_731'
            expected = m.summarize(MASTER, [*base, valid], {})
            expected['detail_context_unverified'][route] += 1
            for pair in permutations([valid, invalid]):
                with self.subTest(route=route):
                    actual = m.summarize(MASTER, [*base, *pair], {})
                    self.assertEqual(actual, expected)
                    self.assertNotIn('SYNTH_PRIVATE', json.dumps(actual))

    def test_channel_echo_cannot_replace_missing_list_context(self):
        base, detail, root, field, value = self.inputs('n_channel')
        detail[2][root][field] = value
        self.assert_excluded('n_channel', base[1:], detail)


if __name__ == '__main__':
    unittest.main()
