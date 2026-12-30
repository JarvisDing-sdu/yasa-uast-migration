"""Independently compare effective record initializer keys in C functions."""
from collections import Counter
import sys
from events import D,reference,kind,operations,pos,name
from fields import source,probe,compare,signature,project

out=D/'layouts'

def extract(item):
    key,row=item
    return key,reference(row,D/'clang-layouts.so')

def expected(ref):
    result=Counter()
    outside=0
    definitions=Counter()
    for fn,events in ref['records'].items():
        for op,line,payload in events:
            if op=='external':
                outside+=1
                continue
            assert op=='init'
            path,sequence,n=payload.split('|')
            assert (len(sequence.split(',')) if sequence else 0)==int(n)
            definitions[source(path)]+=1
            result[fn,line,int(n),sequence]+=1
    return result,outside,definitions

def label(key):
    if key.get('type')=='Identifier':return name(key)
    return '#'+str(key.get('value'))

def actual(tree,src):
    fns=set()
    excluded=Counter()
    result=Counter()
    for fn in kind(tree,'FunctionDefinition'):
        if not fn.get('body') or pos(fn)[0]!=src:continue
        owner=name(fn['id'])
        assert owner and owner not in fns
        fns.add(owner)
        for n in operations(fn['body'],excluded):
            if n['type']!='ObjectExpression':continue
            meta=n.get('_meta',{})
            if meta.get('clang',{}).get('kind')!='InitListExpr' or meta.get('isArray'):continue
            if pos(n)[0]!=src:
                excluded['outside-primary']+=1
                continue
            keys=[label(p['key']) for p in n['properties']]
            result[owner,pos(n)[1] or -1,len(keys),','.join(keys)]+=1
    return fns,result,excluded

def review(ref,t,src):
    want,external,definitions=expected(ref)
    fns,got,excluded=actual(t,src)
    assert set(ref['records'])==fns
    match=[sum((project(got,n)&project(want,n)).values()) for n in (1,2,3,4)]
    return dict(functions=len(fns),want=sum(want.values()),got=sum(got.values()),match=match,
                slots=sum(k[2]*v for k,v in want.items()),definitions=definitions,
                missing=sorted((want-got).items()),extra=sorted((got-want).items()),
                external=external,excluded=excluded,expectedHash=signature(want),resultHash=signature(got))

if __name__=='__main__':
    out.mkdir(exist_ok=True)
    mode,*projects=sys.argv[1:]
    for p in projects:
        if mode=='reference':probe(p,out=out,extract=extract)
        else:compare(mode,p,out=out,review=review,stats=('want','got','slots','external'))
