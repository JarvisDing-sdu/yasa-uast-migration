"""Measure repeated source sites in UAST nodes, without assuming a one-to-one diagnostic mapping."""
import argparse
from collections import Counter,defaultdict
from compression import zstd
import json
from pathlib import Path
from scope import PLAN, verify, obj, save, sha, sig
from inspect_trees import batch_file
from project import nodes

CATEGORIES=('dependent_name_resolution','dependent_member_resolution','dependent_construction','nested_switch_label_control_flow')


def instances(tree,root):
    seen=Counter()
    for x in nodes(tree):
        m=x.get('_meta') or {}
        clang=m.get('clang') or {}
        spelling=(m.get('clangLookup') or {}).get('spelling') or ''
        if m.get('clangDependent') and x.get('type')=='Identifier':
            reason=CATEGORIES[0]
        elif m.get('clangDependent') and x.get('type')=='MemberAccess':
            reason=CATEGORIES[1]
        elif clang.get('kind')=='CXXUnresolvedConstructExpr' and x.get('type')=='NewExpression':
            reason=CATEGORIES[2]
            spelling=clang.get('type','')
        elif m.get('clangNestedSwitchLabel'):
            reason=CATEGORIES[3]
            spelling=str((m.get('clangCaseTest') or {}).get('value',''))
        else:
            continue
        loc=m.get('originalLocation') or {}
        file=loc.get('physicalFile') or loc.get('sourcefile') or ''
        if file.startswith(root+'/'):
            file=file[len(root)+1:]
        key=(reason,file,(loc.get('start') or {}).get('line',0),clang.get('kind',''),spelling)
        seen[key]+=1
    return seen


def stats(site_rows,inventory):
    out={}
    for i,key in enumerate(CATEGORIES):
        cat=[(site[1:],ids) for site,ids in site_rows if site[0]==key]
        rank=sorted(cat,key=lambda s:(-len(s[1]),s[0]))
        expected={k:v[key] for k,v in inventory.items() if v.get(key)}
        actual=Counter()
        for site,ids in cat:
            actual.update(ids)
        out[key]=dict(diagnosticCount=sum(expected.values()),observations=actual.total(),
            unmatched=sum(actual[k]!=expected.get(k,0) for k in set(actual)|set(expected)),
            groups=len(cat),recurring=sum(len(ids)>1 for _,ids in cat),
            multiple=sum(sum(ids.values()) for _,ids in cat if len(ids)>1),
            located=sum(sum(ids.values()) for pos,ids in cat if pos[0] and pos[1]),
            top=[[pos,len(ids),sum(ids.values())] for pos,ids in rank[:4]])
    return out


def collect(work,n):
    target=work/'receipts'/n
    d=target/'compat' if n=='jolt' else target
    keyname='jolt-compat' if n=='jolt' else n
    scope,entries=verify(target)
    rows=obj(d/'manifest.json')['results']
    raw=obj(d/'export.json')['outputs']
    sites=defaultdict(dict)
    inventory={}
    count=0
    for row in rows:
        key=row['entryId']
        inventory[key]=row.get('conversionDiagnostics',{})
        if not any(inventory[key].get(r) for r in CATEGORIES):continue
        data=batch_file(work,keyname,row)
        assert key in entries and sha(data)==raw[key][1]
        tree=json.loads(data)
        for pos,freq in instances(tree,scope['root']).items():
            sites[pos][key]=freq
        del data,tree
        count+=1
        if count%40==0:print(n,count,'trees inspected',flush=True)
    items=[[list(k),v] for k,v in sorted(sites.items())]
    blob=json.dumps(items,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
    (d/'sites.json.zst').write_bytes(zstd.compress(blob,level=7))
    result=stats(items,inventory)
    save(d/'sites.json',dict(hash=sha(blob),categories=result))
    print(n,[(k,v['observations'],v['groups'],v['unmatched']) for k,v in result.items()],flush=True)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('work',type=Path)
    ap.add_argument('names',choices=PLAN,nargs='+')
    a=ap.parse_args()
    for name in a.names:
        collect(a.work.resolve(),name)
