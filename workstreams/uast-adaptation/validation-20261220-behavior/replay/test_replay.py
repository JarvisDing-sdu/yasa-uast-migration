"""Negative controls for joint observations, path ordering and checkout replay."""
from copy import deepcopy
import io,unittest
from test_verification import mutate
from recheck import obj
import headers,check_live,check_pairs,sourcecheck

class JointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root=cls.suites[0]
        cls.paired=cls.suites[-1]
        cls.rerun=obj(cls.live/'live-sample.json')
        assert cls.rerun['passes']['auto']==cls.rerun['passes']['off']

    def test_whole_step_order_in_header(self):
        # Individual steps are all valid and mapped to the correct file.
        # Merely checking the set of lines would accept this reversal.
        path='header10-auto/header-default-0-cpp/a/report.sarif'
        altered=obj(self.root/path)
        flow,=altered['runs'][0]['results']
        steps=flow['codeFlows'][0]['threadFlows'][0]['locations']
        def is_field(step):
            z=step['location']['physicalLocation']
            return z['artifactLocation']['uri'].endswith('/cells.hpp') and z['region']['startLine'] in (3,5)
        a,b=[i for i,s in enumerate(steps) if is_field(s)]
        steps[a],steps[b]=steps[b],steps[a]
        with self.assertRaises(AssertionError):headers.check(mutate(self.root,path,altered),self.root)

    def test_same_label_run_loses_control(self):
        path='pairs10auto/pair-equal-00-c/seen-a/report.sarif'
        altered=obj(self.paired/path)
        altered['runs'][0]['results'].pop()
        self.assertTrue(altered['runs'][0]['results'])
        with self.assertRaises(AssertionError):check_pairs.check(mutate(self.paired,path,altered),self.root)

    def test_wrong_payload_with_correct_marker(self):
        path='pairs10auto/pair-equal-00-c/numeric.json'
        altered=obj(self.paired/path)
        altered['a']['actual'][0][1]=99
        with self.assertRaises(AssertionError):check_pairs.check(mutate(self.paired,path,altered),self.root)

    def inconsistent(self,change):
        # Apply the same edit in both modes. Agreement between the modes
        # alone should not serve as an oracle for either of them.
        edited=deepcopy(self.rerun)
        for rows in edited['passes'].values():change(rows)
        self.assertEqual(edited['passes']['auto'],edited['passes']['off'])
        with self.assertRaises(AssertionError):check_live.check_receipt(edited,self.suites,True)

    def test_replayed_source_mismatch(self):
        self.inconsistent(lambda rows:rows[0]['sources'].update({'main.c':'0'*64}))

    def test_omitted_build(self):
        self.inconsistent(lambda rows:rows.pop())

    def test_duplicate_build(self):
        self.inconsistent(lambda rows:rows.append(rows[0]))

    def test_swap_identical_payloads(self):
        def swap(rows):
            x,=[r for r in rows if r['group']=='twins']
            self.assertEqual(x['values'][0][1],x['values'][1][1])
            self.assertTrue(x['markers'].startswith('AB'))
            x['markers']='BA'+x['markers'][2:]
        self.inconsistent(swap)

    def test_corrupted_source_coordinates(self):
        origins=obj(self.exports/'origins/mesh.json')
        index=obj(self.exports/'beh10real/mesh.packed.json')
        found={}
        for item in origins.values():
            for x in item.get('locations',{}).get('writes',[]):
                site=x['file'],x['line']
                if site in found:
                    x['lineHash']='0'*64
                    with self.assertRaises(AssertionError):sourcecheck.summary(origins,index)
                    return
                found[site]=x['lineHash']
        self.fail('Expected the same physical header location in several translations')

def run(suites,live,exports):
    JointTests.suites=suites
    JointTests.live=live
    JointTests.exports=exports
    tests=unittest.defaultTestLoader.loadTestsFromTestCase(JointTests)
    log=io.StringIO()
    result=unittest.TextTestRunner(verbosity=2,stream=log).run(tests)
    if not result.wasSuccessful() or result.skipped:raise ValueError(log.getvalue())
    return result.testsRun
