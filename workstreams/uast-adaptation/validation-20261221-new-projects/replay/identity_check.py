"""Explain strict tree mismatches, keeping the strict result unchanged."""
import argparse
from collections import Counter
from compression import zstd
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path
import re

from scope import PLAN, obj, save, normalize, sha
from inspect_trees import batch_file
from census import uast_sites
import json

ROLES=normalize.__globals__['roles']+b'|typeAliasDeclId'
TIMES=normalize.__globals__['times']
IDS=re.compile(rb'"('+ROLES+rb')":"(0x[0-9a-f]+)"')
KIND=re.compile(rb'"kind":"([^"]{1,85})",$')
MANGLED=re.compile(rb'"mangledName":"([^"]+)"')


def supplement(task):
    work,project,key,row=task
    directory=work/'individual'/project
    dest=work/'identities'/project/(key+'.extra')
    if dest.exists():return obj(dest)
    a=batch_file(work,project,row)
    b=zstd.decompress((directory/(key+'.json.zst')).read_bytes())
    assert sha(a)==obj(work/'validated'/project/(key+'.json'))['rawSHA']
    assert sha(b)==obj(directory/(key+'.json'))['tree']['rawSHA']
    left,right=MANGLED.findall(a),MANGLED.findall(b)
    # A second, deliberately weaker check, kept separate from strict equality.
    summary=dict(mangledCount=[len(left),len(right)],ordered=left==right,
                 sameMultiset=Counter(left)==Counter(right))
    if left!=right:
        summary['firstChange']=next(([i,x.decode(),y.decode()] for i,(x,y) in enumerate(zip(left,right)) if x!=y),None)
    del a
    summary['singleSites']=uast_sites(json.loads(b),row['sourceFile'])
    save(dest,summary)
    return summary


def indices(left,right):
    # Strip only addresses, keeping even the fact that a reference might be null.
    def scrub(s):
        return IDS.sub(lambda m:m[0] if m[2]==b'0x0' else b'"'+m[1]+b'":"<address>"', s)
    a,b=scrub(left),scrub(right)
    if a!=b:
        i=next((k for k,(x,y) in enumerate(zip(a,b)) if x!=y),min(len(a),len(b)))
        return dict(classification='payload',index=i,examples=[s[max(0,i-90):i+140].decode(errors='replace') for s in (a,b)])
    del b
    left_ids,right_ids={},{}
    bad_l,bad_r=set(),set()
    for x,y in zip(IDS.finditer(left),IDS.finditer(right),strict=True):
        assert x[1]==y[1]
        if x[2]==b'0x0': continue
        if left_ids.setdefault(x[2],y[2])!=y[2]:
            bad_l.add(x[2])
        if right_ids.setdefault(y[2],x[2])!=x[2]:
            bad_r.add(y[2])
    assert bad_l or bad_r
    used=Counter()
    sample=[]
    for x,y in zip(IDS.finditer(left),IDS.finditer(right),strict=True):
        if x[2] not in bad_l and y[2] not in bad_r:continue
        tag=KIND.search(left[max(x.start()-100,0):x.start()])
        code=x[1].decode()+'/'+(tag[1].decode() if tag else '?')
        used[code]+=1
        if len(sample)<6:
            sample.append([code,x[2].decode(),y[2].decode(),x.start(),y.start()])
    # Distinguish the identity of an expression instance from a declaration reference.
    neutral=all(k.startswith('id/') and k.endswith(('Literal','Expr','Operator','Stmt')) for k in used)
    return dict(classification='expressionIdentity' if neutral else 'identityReview',payload=sha(a),
       split=len(bad_l),join=len(bad_r),roles=dict(used),examples=sample)


def compare(task):
    work,project,key,row=task
    base=work/'individual'/project
    dest=work/'identities'/project/(key+'.json')
    if dest.exists():return obj(dest)
    x=batch_file(work,project,row)
    y=zstd.decompress((base/(key+'.json.zst')).read_bytes())
    ref=obj(work/'validated'/project/(key+'.json'))
    actual=obj(base/(key+'.json'))['tree']
    assert sha(x)==ref['rawSHA'] and sha(y)==actual['rawSHA'] and ref['normal']!=actual['normal']
    diff=indices(TIMES.sub(rb'"\1":0',x),TIMES.sub(rb'"\1":0',y))
    diff.update(batch=ref['rawSHA'],single=actual['rawSHA'])
    save(dest,diff)
    return diff


def review(work,project,jobs):
    keyname=project if project!='jolt' else project+'-compat'
    directory=work/'receipts'/project if project!='jolt' else work/'receipts/jolt/compat'
    destination=work/'identities'/keyname
    destination.mkdir(parents=True,exist_ok=True)
    rows={r['entryId']:r for r in obj(directory/'manifest.json')['results']}
    base=work/'individual'/keyname
    tasks=[(work,keyname,k,row) for k,row in rows.items() if (base/(k+'.json.zst')).is_file() and (base/(k+'.json')).is_file()]
    results={}
    with ProcessPoolExecutor(max_workers=jobs,mp_context=get_context('spawn')) as pool:
        for i,(t,v) in enumerate(zip(tasks,pool.map(compare,tasks),strict=True),1):
            results[t[2]]=v
            if i%25==0:print(project,i,len(tasks),flush=True)
    print(project,Counter(a['classification'] for a in results.values()),flush=True)
    if (directory/'single-trees.json').exists():
        assert set(results)=={k for k,v in obj(directory/'single-trees.json').items() if not v['same']}
        with ProcessPoolExecutor(max_workers=jobs,mp_context=get_context('spawn')) as pool:
            for i,(t,value) in enumerate(zip(tasks,pool.map(supplement,tasks),strict=True),1):
                results[t[2]]['supplement']=value
                if i%20==0:print('symbol check',project,i,len(tasks),flush=True)
        save(directory/'identities.json',results)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('names',choices=PLAN,nargs='+')
    p.add_argument('--jobs',type=int,default=1)
    a=p.parse_args()
    for n in a.names:review(a.work.resolve(),n,a.jobs)
