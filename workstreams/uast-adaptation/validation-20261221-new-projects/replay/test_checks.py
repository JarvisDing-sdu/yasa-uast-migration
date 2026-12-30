"""Falsification checks. All mutations are in memory, never edits to project evidence."""
from copy import deepcopy
import json
from pathlib import Path
import unittest
from anchors import uproj,expectation,bindings
from audit_projects import compressed
from audit_values import summarize
from capture import BUNDLE,open_archive
from identity_check import indices
from census import uast_sites
from project import nodes
from scope import obj
from page import page,DEST
from header_report import HEADERS,classify,source_lines
from read_headers import actual


class Guards(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bank=open_archive(BUNDLE)

    def setUp(self):
        folder=self.bank/'hdf5/samples/inc2'
        self.site=obj(folder/'input.json')['expected']
        self.path=obj(folder/'compile_commands.json')[0]['file']
        self.trace=[dict(file=self.path,line=k,site=[k],values=vals.copy(),count=2) for k,vals in self.site]

    def outcome(self):
        return summarize(self.site,self.trace,self.path)

    def test_swap_same_set_fails(self):
        self.trace[0]['values'],self.trace[1]['values']=self.trace[1]['values'],self.trace[0]['values']
        self.assertEqual(self.outcome()['wrong'],[self.site[0][0],self.site[1][0]])

    def test_missing_repeated_and_unknown(self):
        del self.trace[0]
        self.trace[0]['values']=None
        self.trace.insert(2,self.trace[1].copy())
        out=self.outcome()
        self.assertEqual([p['status'] for p in out['points'][:3]],['missing','unknown','repeated'])
        self.assertFalse(out['ordered'])

    def test_extra_value_and_exclusion(self):
        self.trace[0]['values']=[10,14]
        self.trace[1]['values']=[7,9]
        self.assertEqual([p['status'] for p in self.outcome()['points'][:2]],['extra','excluded'])

    def test_wrong_location(self):
        self.trace[0]['site']=[42]
        with self.assertRaises(AssertionError):self.outcome()
        self.trace[0]['site']=[self.trace[0]['line']]
        self.trace[0]['file']='other.c'
        with self.assertRaises(AssertionError):self.outcome()

    def test_reorder_detected_even_if_all_values_right(self):
        self.trace.reverse()
        self.assertFalse(self.outcome()['ordered'])

    def test_expression_reordered(self):
        fn='H5VM_vector_inc'
        defs=compressed(self.bank/'hdf5/anchor/uast.json.zst')
        d=next(x for x in defs if x['id']['name']==fn)
        self.assertEqual(uproj(fn,d),expectation(fn))
        write=next(x for x in nodes(d['body']) if x.get('type')=='AssignmentExpression')
        write['left'],write['right']=write['right'],write['left']
        self.assertNotEqual(uproj(fn,d),expectation(fn))

    def test_bad_call_target_survives_name_match(self):
        defs=compressed(self.bank/'libxmp/anchor/uast.json.zst')
        funcs={x['id']['name']:[x['_meta']['clang']['id']] for x in defs}
        d=next(x for x in defs if x['id']['name']=='mgetc')
        self.assertTrue(all(link[-1] for link in bindings(d,funcs)))
        call=next(x for x in nodes(d['body']) if x.get('type')=='CallExpression')
        call['callee']['_meta']['clangDeclarationId']=funcs['mgetc'][0]
        self.assertEqual(uproj('mgetc',d),expectation('mgetc'))
        self.assertFalse(all(link[-1] for link in bindings(d,funcs)))

    def test_postfix_is_not_prefix(self):
        d=compressed(self.bank/'libxmp/anchor/batch.json.zst')
        item=obj(self.bank/'libxmp/anchor/raw.json')
        f=item['source']
        self.assertIn(('increment',35,'post++'),uast_sites(d,f))
        node=next(x for x in nodes(d) if x.get('type')=='UnaryExpression' and x.get('operator')=='++'
                  and x['_meta']['originalLocation']['start']['line']==35)
        node['isSuffix']=False
        self.assertNotIn(('increment',35,'post++'),uast_sites(d,f))
        self.assertIn(('increment',35,'pre++'),uast_sites(d,f))

    def test_reference_identity_and_literal_value(self):
        body=b'{"id":"0xaa","declarationId":"0xaa","name":"x","value":4}'
        altered=body.replace(b'"declarationId":"0xaa"',b'"declarationId":"0xbb"')
        self.assertEqual(indices(body,altered)['classification'],'identityReview')
        self.assertEqual(indices(body,body.replace(b':4',b':5'))['classification'],'payload')

    def test_static_vs_driver(self):
        root=self.bank/'controls/header-pragma-angle'
        for mode in ('auto','off'):
            row=obj(root/'dump.json')[mode]
            self.assertEqual((row['definition'],row['call']),(0,1))
            self.assertEqual(obj(root/mode/'observed/result.json')['assessment']['points'][0]['seen'],[[7]])

    def test_distinct_comparison(self):
        doc=obj(DEST/'summary.json')
        self.assertEqual((doc['projects']['jolt']['exported'],doc['trial']['exported']),(0,138))
        self.assertEqual(doc['total']['readings'],64)
        self.assertEqual(doc['total']['selected'],sum(d['selected'] for d in doc['projects'].values()))
        self.assertEqual(doc['languages']['c']['slots']['changed'],{'wrong':6,'unknown':4})

    def test_header_identity_needs_both_name_and_location(self):
        raw={'clang':[['a.h',8,11,14,'f']], 'uast':[['b.h',8,'f'],['a.h',8,'g'],['a.h',9,'f']]}
        flags=[['a.h',7,10,'system']]
        self.assertEqual(list(classify(raw,flags)),[(('a.h',8,'f'),'nameDifference','system')])
        self.assertEqual(list(source_lines(classify(raw,flags))),[(('a.h',8),False,'system',['f'])])
        raw['uast'].append(['a.h',8,'f'])
        self.assertEqual(list(source_lines(classify(raw,flags))),[(('a.h',8),True,'system',['f'])])

    def test_header_template_names_share_body_line(self):
        raw={'clang':[['v.inl',8,11,14,'Vec<T>'],['v.inl',8,11,14,'Vec']], 'uast':[['v.inl',8,'Vec<T>']]}
        flags=[['v.inl',7,10,'local-warning'],['v.inl',8,15,'system']]
        self.assertEqual(list(source_lines(classify(raw,flags))),[(('v.inl',8),True,'mixed',['Vec','Vec<T>'])])
        self.assertEqual(list(source_lines(classify(raw,[])))[0][2],'noMapping')

    def test_header_physical_alias_and_missing_body(self):
        folder=self.bank/'hdf5/anchor'
        tree=compressed(folder/'batch.json.zst')
        root=Path(obj(self.bank/'hdf5/scope.json')['root'])
        header='src/src/H5VMprivate.h'
        check=lambda:actual(tree,root,{header})
        key=(header,138,'H5VM_vector_reduce_product')
        self.assertIn(key,check())
        fn=next(d for d in nodes(tree) if d.get('type')=='FunctionDefinition'
            and (d.get('id') or {}).get('name')==key[2] and d.get('body'))
        loc=fn['body']['_meta']['originalLocation']
        loc['physicalFile']=str(root/'elsewhere.h')
        self.assertNotIn(key,check())
        loc['physicalFile']=str(root/header)
        self.assertIn(key,check())
        del fn['body']
        self.assertNotIn(key,check())

    def test_header_counts_against_independent_overload_check(self):
        supplement=open_archive(HEADERS)
        refs=obj(self.bank/'assimp/header-sites.json')['units']
        data=compressed(supplement/'assimp.json.zst')
        seen=lost=0
        for k,record in refs.items():
            path='src/include/assimp/color4.inl'
            r=data[k]
            ref={(p,l,n) for p,l,a,b,n in r['clang'] if p==path and n=='operator[]'}
            found=ref.intersection(map(tuple,r['uast']))
            self.assertEqual(len(ref),len(record['reference']))
            self.assertEqual(len(found),len(record['observed']))
            seen+=bool(ref)
            lost+=bool(ref and not found)
        self.assertEqual((seen,lost),(203,167))

    def test_page(self):
        html=page()
        self.assertEqual((DEST/'readings.html').read_text(),html)
        self.assertEqual(html.count('<tr data-p='),64)
        self.assertEqual(html.count('data-slot="changed"'),12)
        self.assertEqual(html.count('data-s="wrong"'),6)
        self.assertEqual(html.count('data-s="unknown"'),27)


if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    unittest.main()
