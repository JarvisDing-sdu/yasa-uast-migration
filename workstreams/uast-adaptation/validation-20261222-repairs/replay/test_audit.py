"""Negative controls for the scoring rules. No benchmark archive or executable required."""
import unittest
from pathlib import Path

from structural_checks import header_sites
from behavior_checks import summarize
from observe import summarize as assess
from identity_check import indices


class ReferenceCoverage(unittest.TestCase):
    def test_same_line_different_name_is_not_a_match(self):
        ref = [['inc/a.h', 41, 80, 88, 'next']]
        for seen in ([], [['inc/b.h', 41, 'next']], [['inc/a.h', 42, 'next']], [['inc/a.h', 41, 'prev']]):
            total, found, missing = header_sites(dict(clang=ref, uast=seen))
            self.assertEqual(total,{('inc/a.h', 41)})
            self.assertFalse(found)
            self.assertEqual(missing,{('inc/a.h', 41, 'next')})

    def test_overloads_and_duplicate_locations_are_not_independent_lines(self):
        ref = [['a.h', 1, 4, 14, 'f'], ['a.h', 1, 20, 40, 'f'], ['a.h', 1, 48, 72, 'g']]
        total, found, missing = header_sites(dict(clang=ref, uast=[['a.h', 1, 'f']]))
        self.assertEqual(total,found)
        self.assertEqual(len(total),1)
        self.assertEqual(missing,{('a.h', 1, 'g')})

    def test_same_name_different_payload_or_identity_is_still_different(self):
        ref = b'[{"kind":"DeclRefExpr","id":"0xee","name":"a"},{"kind":"DeclRefExpr","id":"0xee","name":"a"}]'
        value = ref.replace(b'"a"',b'"b"',1)
        self.assertEqual(indices(ref,value)['classification'],'payload')
        split = ref.replace(b'0xee',b'0x70',1)
        self.assertEqual(indices(ref,split)['classification'],'expressionIdentity')
        lhs,rhs = (s.replace(b'"id"',b'"clangDeclarationId"') for s in (ref,split))
        self.assertEqual(indices(lhs,rhs)['classification'],'identityReview')


class BehaviorCoverage(unittest.TestCase):
    def test_unknown_repetition_superset_and_wrong_value_are_distinct(self):
        def sample(values):
            return dict(file='main.c',line=7,site=[7],count=2,values=values)
        for inputs,status in [([], 'missing'), ([None], 'unknown'), ([[9]], 'wrong'), ([[9,14]], 'extra'),
                              ([[7,9]], 'excluded'), ([[14],[14]], 'repeated'), ([[14]], 'exact')]:
            point = assess([[7,[14]]],list(map(sample,inputs)),Path('main.c'))
            self.assertEqual(point['points'][0]['status'],status)
            self.assertEqual(bool(point['wrong']),status!='exact')

    def test_only_observed_pre_fix_rows_have_a_baseline(self):
        item = dict(group='sample', program='p',stage='partial',auto='3',off='3',
                    result='exact',offResult='exact',oldResult='wrong')
        group = summarize([item,dict(item,oldResult='unknown'),
                           dict(item,program='q',oldResult='',stage='complete',offResult='unknown',off='unknown')])
        self.assertEqual((group['programs'],group['partial'],group['points']),(2,1,3))
        self.assertEqual(group['previous'],dict(unknown=1,wrong=1))
        self.assertEqual(group['auto'],dict(exact=3))
        self.assertEqual(group['different'],1)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    unittest.main()
