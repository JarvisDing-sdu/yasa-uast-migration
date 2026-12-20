"""Deliberately damage copies of measurements in memory. These are checks of the scorer only."""
from copy import deepcopy
from collections import Counter
import json

from readback import catalog, obj
from receipts import verify_inputs, raster
from check_values import read_one, layouts
from current import type_receipt
from type_impact import project_tree


def encoded(data):
    return json.dumps(data,separators=(',',':')).encode()


def replace(root,edits):
    return type(root)(data={**root.bank,**{str(name):body for name,body in edits.items()}})


def run(results,reference,transfer,trees):
    accepted=[]
    def check(name,root,edits,test):
        assert edits and all(k.read_bytes()!=val for k,val in edits.items())
        try:
            test(replace(root,edits))
        except (ValueError,AssertionError,KeyError):
            accepted.append(name)
        else:
            raise AssertionError(('invalid measurement passed',name))

    plan=verify_inputs(results/'raster',raster)
    for language in ('c','cpp'):
        name='word-copy-'+language
        def assess(b):
            v,g,_=read_one(b,'raster13',plan,name,plan['cases'][name])
            assert not g and v==plan['cases'][name]['expected']
        assess(results)
        for mode in catalog.modes:
            folder=results/'raster13'/mode/name
            event=folder/'observed/measure.jsonl'
            records=list(map(json.loads,event.read_bytes().splitlines()))
            assert len(records)==6
            variants={'missing':records[1:],'duplicate':records+[records[-1]],
                      'permuted':[records[1],records[0],*records[2:]]}
            for kind in ('wrong integer','wrong line','wrong file','unknown','boolean'):
                variant=deepcopy(records)
                x=variant[4]
                if kind=='wrong integer':x['first']['value']+=1
                if kind=='wrong line':x['line']+=1
                if kind=='wrong file':x['file']='another.c'
                if kind=='unknown':x['first']=dict(kind='BinaryExpression',value=None)
                if kind=='boolean':x['first']['value']=True
                variants[kind]=variant
            for kind,rows in variants.items():
                check(kind,results,{event:b''.join(encoded(row)+b'\n' for row in rows)},assess)
            md=folder/'control/report/analysis-manifest.json'
            meta=obj(md)
            meta['units'][0]['frontend']['actual']='cli' if mode=='auto' else 'native'
            check('wrong frontend',results,{md:encoded(meta)},assess)
            tree=folder/'control/report/units'/meta['units'][0]['unitId']/'uast.json'
            payload=obj(tree)
            payload['type']='Sequence'
            check('broken root',results,{tree:encoded(payload)},assess)
            payload=obj(tree)
            payload['_meta']['parseErrors']=[{'line':2}]
            check('syntax diagnostic',results,{tree:encoded(payload)},assess)

    # Values alone cannot validate type provenance or a target's data model.
    def validate(proof):type_receipt(transfer,proof)
    validate(reference)
    file=reference/'type-proof.json'
    for kind in ('wrong declaration','wrong desugaring','duplicate proof'):
        proof=obj(file)
        if kind=='wrong declaration':proof[-1]['node']['id']='0x0'
        if kind=='wrong desugaring':proof[-1]['node']['type']['desugaredQualType']='int'
        if kind=='duplicate proof':proof[-1]=proof[0]
        check(kind,reference,{file:encoded(proof)},validate)

    def model(bank):layouts(bank,'r12')
    model(trees)
    for mode in catalog.modes:
        root=trees/'models12/targets'/mode
        # Change the single and batch exports together. Agreement by itself
        # cannot catch a shared mistake in sizeof or signedness.
        for field,bad in [('clangSizeBytes',99),('integerType','float'),('clangIntegerCast',{'bits':32,'unsigned':True})]:
            from readback import identifiers
            uid=identifiers(obj(trees/'models12/targets/compile_commands.json')[0])
            paths=[root/(uid+'.json'),root/'bulk'/(uid+'.json')]
            corrupt={}
            original={path:encoded(obj(path)) for path in paths}
            # Rule out false rejections caused by decoding/re-encoding the JSON.
            model(replace(trees,original))
            def change(d):
                if isinstance(d,dict):
                    if field in d:d[field]=bad
                    for item in d.values():change(item)
                elif isinstance(d,list):
                    for item in d:change(item)
            for path in paths:
                data=obj(path)
                change(data)
                corrupt[path]=encoded(data)
                assert corrupt[path]!=original[path]
            check('wrong '+field,trees,corrupt,model)

    # The project comparison may disregard a verified integer annotation,
    # never an operand, repeated-id relationship, operator or source location.
    base={'clang':{'kind':'BinaryOperator','type':'Count','id':'0x1'},
          'left':{'id':'0x1'},'operator':'+','right':1,'line':19}
    old,_=project_tree(encoded(base),new=False)
    enhanced=deepcopy(base)
    enhanced['clang']['id']=enhanced['left']['id']='0x66'
    enhanced['clang']['integerType']='unsigned int'
    now,notes=project_tree(encoded(enhanced),new=True)
    assert now==old and notes['types']=={'unsigned int':1}
    for field,value in [('operator','-'),('left',{'id':'0x8'}),('right',2),('line',20)]:
        other,_=project_tree(encoded({**enhanced,field:value}),new=True)
        assert other!=old
        accepted.append('changed '+field)
    assert len(accepted)==57
    return dict(count=len(accepted),rejected=dict(Counter(accepted)))
