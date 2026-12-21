"""F18 regression: synthetic list parent identity evidence only."""
from copy import deepcopy
from itertools import permutations
import json
import unittest

import data02_mapping_probe as m
from test_data02_mapping_probe import MASTER, sources


class MappingR3Tests(unittest.TestCase):
    def inputs(self):
        rows = deepcopy(sources())
        return rows[-1], rows[2], rows[4], rows[3]

    def test_parent_absent_or_matching(self):
        order, listing, channel, _ = self.inputs()
        expected = m.summarize(MASTER, [order, listing, channel], {})
        self.assertEqual(expected['list_context_unverified'], {'n_products': 0})
        self.assertEqual(expected['detail_context_unverified']['n_channel'], 0)
        self.assertEqual(expected['candidate_comparisons']['naver_order_list_context'], {'EXACT_MATCH': 1})
        parent = listing[2]['contents'][0]
        for value in (11, '11', '00011'):
            with self.subTest(value=value):
                parent['originProductNo'] = value
                self.assertEqual(m.summarize(MASTER, [order, listing, channel], {}), expected)
        del parent['originProductNo']
        self.assertEqual(m.summarize(MASTER, [order, listing, channel], {}), expected)

    def test_rejected_parent_has_only_counter_effect(self):
        for value in (None, False, True, 0, -1, 11.0, '', 'invalid-id', ' 11 ', [], {}, 99, '99'):
            with self.subTest(value=value):
                order, listing, channel, _ = self.inputs()
                listing[2]['contents'][0]['originProductNo'] = value
                expected = m.summarize(MASTER, [order, channel], {})
                self.assertEqual(expected['detail_context_unverified']['n_channel'], 1)
                expected['list_context_unverified']['n_products'] += 1
                actual = m.summarize(MASTER, [order, listing, channel], {})
                self.assertEqual(actual, expected)
                for key in ('naver_list_product', 'naver_origin_product', 'naver_combination_option'):
                    self.assertEqual(actual['relation_multiplicity'][key]['distinct_pairs'], 0)

    def test_valid_and_rejected_list_rows_order_independent(self):
        order, valid, channel, _ = self.inputs()
        bad = deepcopy(valid)
        parent = bad[2]['contents'][0]
        parent['originProductNo'] = 'SYNTH_PRIVATE_PARENT_42'
        child = parent['channelProducts'][0]
        child['originProductNo'] = 99
        child['sellerManagementCode'] = 'SYNTH_PRIVATE_CODE_43'
        expected = m.summarize(MASTER, [order, valid, channel], {})
        expected['list_context_unverified']['n_products'] += 1
        for pair in permutations([valid, bad]):
            actual = m.summarize(MASTER, [order, *pair, channel], {})
            self.assertEqual(actual, expected)
            self.assertNotIn('SYNTH_PRIVATE', json.dumps(actual))
        # The same valid and invalid parents can coexist in one response.
        mixed = deepcopy(valid)
        mixed[2]['contents'] += bad[2]['contents']
        self.assertEqual(m.summarize(MASTER, [order, mixed, channel], {}), expected)

    def test_valid_independent_origin_detail_is_preserved(self):
        order, bad, channel, origin = self.inputs()
        bad[2]['contents'][0]['originProductNo'] = None
        expected = m.summarize(MASTER, [order, channel, origin], {})
        expected['list_context_unverified']['n_products'] += 1
        actual = m.summarize(MASTER, [order, bad, channel, origin], {})
        self.assertEqual(actual, expected)
        self.assertEqual(actual['candidate_comparisons']['naver_order_origin_context'], {'EXACT_MATCH': 1})
        self.assertEqual(actual['candidate_comparisons']['naver_order_option_context'], {'EXACT_UNIQUE_CODE_CANDIDATE': 1})

    def test_counter_counts_rejected_candidate_relations_not_ids(self):
        order, listing, channel, _ = self.inputs()
        parent = listing[2]['contents'][0]
        invalid_child = deepcopy(parent['channelProducts'][0])
        invalid_child['originProductNo'] = 99
        parent['channelProducts'] += [invalid_child, {}]
        expected = m.summarize(MASTER, [order, sources()[2], channel], {})
        expected['list_context_unverified']['n_products'] += 2
        self.assertEqual(m.summarize(MASTER, [order, listing, channel], {}), expected)


if __name__ == '__main__':
    unittest.main()
