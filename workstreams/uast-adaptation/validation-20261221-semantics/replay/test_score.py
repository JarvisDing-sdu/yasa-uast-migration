"""Exercise the scorer against incorrect values, traces and references in memory."""
import json
from unittest import TestCase, main
from unittest.mock import patch

from protocol import ROOT, assess, numeric, obj, open_archive, previous
from post import EXTRA
from score import measured


class ReadingTests(TestCase):
    def setUp(self):
        self.item = {'expected': [[4, [3, 7]], [7, [12]]]}
        self.first = dict(file='main.c', line=4, count=2, site=[4], values=[3, 7])
        self.last = dict(file='main.c', line=7, count=2, site=[7], values=[12])

    def test_exact(self):
        row = assess(self.item, [self.first, self.last], 'main.c')
        self.assertEqual(row['wrong'], [])
        self.assertTrue(row['ordered'])
        self.assertEqual(row['unresolved'], 0)

    def test_incomplete_excess_and_unknown(self):
        for candidate in ([3], [3, 7, 9], None):
            with self.subTest(candidate=candidate):
                row = assess(self.item, [dict(self.first, values=candidate), self.last], 'main.c')
                self.assertEqual(row['wrong'], [4])
                self.assertEqual(row['unresolved'], int(candidate is None))

    def test_missing_duplicate_reordered_and_unexpected(self):
        extra = dict(self.first, line=9, site=[9])
        for log in ([self.first], [self.first, self.first, self.last],
                    [self.last, self.first], [self.first, self.last, extra]):
            with self.subTest(log=log):
                self.assertFalse(assess(self.item, log, 'main.c')['ordered'])

    def test_location_and_format(self):
        for edit in (dict(file='other.c'), dict(count=1), dict(site=[5]), dict(values=[3, 3]),
                     dict(values=[7, 3]), dict(values=[True]), dict(values=[]), dict(values=[3.0])):
            with self.subTest(edit=edit), self.assertRaises(AssertionError):
                assess(self.item, [dict(self.first, **edit), self.last], 'main.c')


class ReplayTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bank = open_archive(ROOT/'evidence/combinations.tar.xz')
        cls.group = 'bindings'
        cls.inputs = cls.bank/'inputs'/cls.group
        cls.module = EXTRA[cls.group][0]
        cls.plan = previous.native_programs(cls.inputs, cls.module)
        cls.name = next(iter(cls.plan['cases']))
        cls.folder = cls.bank/'final'/cls.group
        cls.point = cls.folder/'auto'/cls.name/'observed'

    def test_exact_replay(self):
        observed = measured(self.bank, self.group, self.plan, 'final')
        self.assertEqual(observed['auto', self.name][0]['wrong'], [])

    def test_reordered_even_with_matching_saved_summaries(self):
        # Per-site sets are still correct. Only execution order exposes this change.
        trace = self.point/'measure.jsonl'
        logs = numeric.decode(trace)
        item = self.plan['cases'][self.name]
        row = assess(item, logs[::-1], logs[0]['file'])
        self.assertEqual(row['wrong'], [])
        self.assertFalse(row['ordered'])
        summary = self.folder/'auto.json'
        override = {
            str(trace): b'\n'.join(trace.read_bytes().splitlines()[::-1]) + b'\n',
            str(self.point/'result.json'): json.dumps(row).encode(),
            str(summary): json.dumps({**obj(summary), self.name: row}).encode(),
        }
        with patch.dict(self.bank.bank, override), self.assertRaises(AssertionError):
            measured(self.bank, self.group, self.plan, 'final')

    def test_wrong_value_even_when_saved_score_is_correct(self):
        trace = self.point/'measure.jsonl'
        logs = numeric.decode(trace)
        logs[0]['values'] = [logs[0]['values'][0] + 1]
        blob = ''.join(json.dumps(entry)+'\n' for entry in logs).encode()
        with patch.dict(self.bank.bank, {str(trace): blob}), self.assertRaises(AssertionError):
            measured(self.bank, self.group, self.plan, 'final')

    def test_one_compiler_run_missing(self):
        path = self.inputs/'reference.json'
        data = obj(path)
        data['trials'][self.name].pop()
        with patch.dict(self.bank.bank, {str(path): json.dumps(data).encode()}), self.assertRaises(AssertionError):
            previous.native_programs(self.inputs, self.module)


class FixedInputTests(TestCase):
    def test_swapped_outputs_keep_the_set_but_change_two_input_pairs(self):
        # Negative control: swap two readings in memory, leaving the evidence intact.
        bank = open_archive(ROOT/'evidence/fixed-inputs.tar.xz')
        cases = obj(bank/'inputs/fixed_inputs/plan.json')['cases']
        folder = bank/'final/fixed_inputs/auto'
        names = [f'joint-complement-cpp-arg{i}' for i in range(1, 7)]
        logs = [numeric.decode(folder/name/'observed/measure.jsonl') for name in names]
        original = [row[2]['values'][0] for row in logs]
        self.assertEqual(original, [12, 12, 21, 21, 21, 21])
        second, third = logs[1][2], logs[2][2]
        second['values'], third['values'] = third['values'], second['values']
        self.assertEqual(set(original), {row[2]['values'][0] for row in logs})
        mismatches = {}
        for index, (name, log) in enumerate(zip(names, logs, strict=True), 1):
            row = assess(cases[name], log, log[0]['file'])
            self.assertTrue(row['ordered'])
            if row['wrong']:
                mismatches[index] = row['wrong']
        self.assertEqual(mismatches, {2: [second['line']], 3: [third['line']]})


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with Python assertions enabled')
    main()
