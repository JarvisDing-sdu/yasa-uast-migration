"""Deliberate counterexamples for the offline verifier. Never writes test evidence."""
import io, json, unittest
from collections import ChainMap
from pathlib import Path
from bundle import ArchivePath,open_archive
from reference import here
from recheck import obj,read,ground,case_check,summary,graph_check,unique
from anchors import check_label
from compare import score
from fields import scan
from timeline import assess
from control import measured

def mutate(root,path,payload):
    target=root/path
    assert target.exists()
    if not isinstance(payload,bytes):payload=json.dumps(payload).encode()
    assert payload!=target.read_bytes()
    return ArchivePath('.',data=ChainMap({str(target):payload},root.bank))

class ReceiptTests(unittest.TestCase):
    root=None
    order=None
    name='write-via-selected-c'
    round_id='check9-auto-blind'
    folder=round_id+'/'+name
    def marker(self,p):
        return case_check(p,self.round_id,'blind',self.name,self.item,'auto')
    def anchor(self,p):
        return check_label(p,p/self.folder,'blind',self.name,self.item,'a',True)
    @classmethod
    def setUpClass(cls):
        if cls.root is None:cls.root=open_archive(here.parent/'evidence/behavior.tar.xz')
        if cls.order is None:cls.order=open_archive(here.parent/'evidence/visits.tar.xz')
        cls.item=ground(cls.root,'blind')['cases'][cls.name]
        case_check(cls.root,cls.round_id,'blind',cls.name,cls.item,'auto')
        counts,errors=check_label(cls.root,cls.root/cls.folder,'blind',cls.name,cls.item,'a',True)
        assert not errors and counts['bothOnOneLine']>0
    def edited(self,path,mutator):
        doc=obj(self.root/path)
        mutator(doc)
        return mutate(self.root,path,doc)
    def marker_edit(self,part,mutator):
        with self.assertRaises(AssertionError):
            self.marker(self.edited(self.folder+'/'+part,mutator))

    def test_change_source_after_freeze(self):
        path='blind/'+self.name+'/src/main.c'
        with self.assertRaises(AssertionError):
            ground(mutate(self.root,path,self.root.joinpath(path).read_bytes()+b'\n'),'blind')
    def test_alter_one_native_execution(self):
        path='blind/'+self.name+'/reference.json'
        data=obj(self.root/path)
        data['trials'][1]['output']=''
        first=mutate(self.root,path,data)
        ticket=obj(first/'blind/reference.json')
        from reference import digest
        ticket['proofs'][self.name]=digest(first/path)
        with self.assertRaises(AssertionError):
            ground(mutate(first,'blind/reference.json',ticket),'blind')
    def test_duplicate_json_key(self):
        with self.assertRaises(ValueError):
            json.loads('{"x":0,"x":1}',object_pairs_hook=unique)
    def test_swapped_same_line_hash(self):
        path=self.folder+'/a/report.sarif'
        old=obj(self.root/path)
        loc=old['runs'][0]['results'][0]['codeFlows'][0]['threadFlows'][0]['locations'][0]['location']['physicalLocation']
        edges=obj(self.root/self.folder/'a/callgraph.json')['domains'][0]['graph']['edges']
        other,=[x for x in edges.values() if x['targetNodeId'].endswith('.value_b')]
        self.assertEqual(loc['region']['startLine'],other['callSite']['loc']['start']['line'])
        self.assertNotEqual(loc['nodeHash'],other['callSiteNodehash'])
        loc['nodeHash']=other['callSiteNodehash']
        changed=mutate(self.root,path,old)
        # The row and snippet are both still valid. The call identity is wrong.
        self.marker(changed)
        with self.assertRaises(AssertionError):self.anchor(changed)
    def test_unknown_hash_in_intermediate_step(self):
        path=self.folder+'/a/report.sarif'
        def change(doc):
            steps=doc['runs'][0]['results'][0]['codeFlows'][0]['threadFlows'][0]['locations']
            self.assertGreater(len(steps),2)
            steps[1]['location']['physicalLocation']['nodeHash']='not-in-this-tree'
        changed=self.edited(path,change)
        with self.assertRaises(KeyError):self.anchor(changed)
    def test_wrong_endpoint_file(self):
        def change(doc):
            steps=doc['runs'][0]['results'][0]['codeFlows'][0]['threadFlows'][0]['locations']
            steps[-1]['location']['physicalLocation']['artifactLocation']['uri']='another.c'
        self.marker_edit('a/report.sarif',change)
    def test_forged_source_snippet(self):
        def change(doc):
            steps=doc['runs'][0]['results'][0]['codeFlows'][0]['threadFlows'][0]['locations']
            steps[0]['location']['physicalLocation']['region']['snippet']['text']='value_a();'
        self.marker_edit('a/report.sarif',change)
    def test_double_report(self):
        def change(doc):doc['runs'][0]['results']*=2
        self.marker_edit('b/report.sarif',change)
    def test_missing_negative_call(self):
        def change(doc):
            edges=doc['domains'][0]['graph']['edges']
            line=self.item['sites'][self.item['expected'].index('_')]
            key,=[k for k,x in edges.items() if x['targetNodeId'].endswith('.observe_value')
                  and x['callSite']['loc']['start']['line']==line]
            del edges[key]
        self.marker_edit('a/callgraph.json',change)
    def test_missing_unit_in_mixed_profile(self):
        key='all-c_0'
        item=obj(self.root/'units/plan.json')['cases'][key]
        def check(p):case_check(p,'check9-auto-units','units',key,item,'auto')
        check(self.root)
        changed=self.edited('check9-auto-units/'+key+'/profile.json',lambda x:x['units'].pop())
        with self.assertRaises(AssertionError):check(changed)
    def test_changed_build_option(self):
        self.marker_edit('compile_commands.json',lambda x:x[0]['arguments'].insert(1,'-DSWAP'))
    def test_substitute_rule(self):
        self.marker_edit('a.json',lambda x:x[0].update(sources={}))
    def test_silent_extractor_fallback(self):
        self.marker_edit('a/analysis-manifest.json',lambda x:x['units'][0]['frontend'].update(actual='cli-fallback'))
    def test_lost_entrypoint(self):
        self.marker_edit('b/analysis-manifest.json',lambda x:x['domains'][0].update(entryPointCount=0))
    def test_syntax_error(self):
        self.marker_edit('tree.json',lambda x:x['_meta'].update(parseErrors=['example']))
    def test_wrong_root(self):
        self.marker_edit('tree.json',lambda x:x.update(type='Sequence'))
    def test_hidden_partial(self):
        self.marker_edit('tree.json',lambda x:x['_meta']['clangBackend']['unsupported'].update(missing=1))
    def test_changed_result(self):
        self.marker_edit('result.json',lambda x:x.update(actual='A'*len(x['actual'])))
    def test_binary_equivalence_does_not_pass(self):
        record=dict(sites=[1,2,3,4],expected='AB__')
        row=score(record,[[2],[1,2]])
        self.assertEqual(row['actual'],'B+__')
        self.assertEqual(row['wrong'],[1,2])
        self.assertEqual(summary([row])['missedByBinaryComparison'],2)

    def integer_failure(self,mutation):
        run,name='ints9auto','counted-reorder-c'
        item=obj(self.root/'numbers/plan.json')['cases'][name]
        path=run+'/'+name+'/measure.jsonl'
        data=[json.loads(row) for row in read(self.root/path).splitlines()]
        case_check(self.root,run,'numbers',name,item,'auto')
        mutation(data)
        changed=mutate(self.root,path,b''.join(json.dumps(row).encode()+b'\n' for row in data))
        with self.assertRaises((AssertionError,ValueError)):
            case_check(changed,run,'numbers',name,item,'auto')
    def test_numeric_zero_versus_unknown(self):
        def unknown(data):
            zero=next(x for x in data if x['first']['value']==0)
            zero['first']=dict(kind='Unknown',value=None)
        self.integer_failure(unknown)
    def test_bool_cannot_stand_for_zero(self):
        self.integer_failure(lambda data:next(x for x in data if x['first']['value']==0)['first'].update(value=False))
    def test_integer_read_from_another_line(self):
        self.integer_failure(lambda data:data[0]['second'].update(value=data[1]['line']))
    def test_unordered_integer_readings(self):
        self.integer_failure(lambda data:data.reverse())

    def repeated(self,mutation):
        case='copy-5-c'
        item=obj(self.order/'timeline/plan.json')['cases'][case]
        events=[json.loads(t) for t in read(self.order/f'visits9auto/{case}/measure.jsonl').splitlines()]
        source=events[0]['file']
        self.assertFalse(assess(item,events,source)['wrong'])
        mutation(events)
        result=assess(item,events,source)
        self.assertTrue(result['wrong'])
        return result
    def test_dropped_iteration_preserving_final_state(self):
        def change(data):del data[5:9]
        result=self.repeated(change)
        self.assertEqual(result['expected'][-3:],result['actual'][-3:])
        self.assertFalse(result['ordered'])
    def test_duplicate_visit(self):
        self.repeated(lambda data:data.insert(2,data[2]))
    def test_same_site_values_out_of_order(self):
        def swap(data):
            self.assertEqual(data[2]['line'],data[6]['line'])
            data[2],data[6]=data[6],data[2]
        self.assertTrue(self.repeated(swap)['ordered'])
    def test_metadata_on_read_boundary(self):
        data=b'{"clangTrivialCopy":"copy","clangArrayResult":{},"clangReadOnlyLvalue":true}'
        want={'clangArrayResult':1,'clangReadOnlyLvalue':1,'clangTrivialCopy':1}
        for i in range(len(data)+1):self.assertEqual(scan([data[:i],data[i:]]),want)

def run(root,order):
    ReceiptTests.root=root
    ReceiptTests.order=order
    log=io.StringIO()
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(ReceiptTests)
    result=unittest.TextTestRunner(verbosity=2,stream=log).run(suite)
    if not result.wasSuccessful() or result.skipped:raise ValueError(log.getvalue())
    return result.testsRun

if __name__=='__main__':
    unittest.main(verbosity=2)
