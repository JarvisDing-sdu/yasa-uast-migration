"""Follow the same two out-of-line operators through the original Assimp target."""
import argparse
from collections import Counter
from compression import zstd
from concurrent.futures import ThreadPoolExecutor,as_completed
import json
from pathlib import Path
import re
import subprocess

from scope import PLAN, verify, sha, sig, save, obj, require_space, digest
from inspect_trees import batch_file
from clang_reference import stream_json
from anchors import relevant, cproj, uproj, expectation

QUERIED='aiColor4t::operator[]'
SIGNATURES=['TReal (unsigned int) const','TReal &(unsigned int)']


def chain(text,header,root):
    edges=[]
    current=''
    line=0
    for s in text.splitlines():
        if not s.startswith('# '):
            line+=1
            continue
        m=re.match(r'^# (\d+) "([^"]+)"(.*)$',s)
        if not m:
            line+=1
            continue
        file=m[2]
        flags=m[3].split()
        if '1' in flags:
            edges.append((current,line,file,flags))
            if file.endswith('/color4.inl') and Path(file).resolve()==header:
                out=[]
                for origin,lineno,child,entry in edges:
                    src=Path(origin)
                    if not src.is_absolute() or not src.resolve().is_relative_to(root): continue
                    lines=src.read_text(errors='replace').splitlines()
                    directive=lines[lineno-1].strip() if 1<=lineno<=len(lines) else ''
                    out.append([str(src.resolve().relative_to(root)),lineno,directive,str(Path(child).resolve().relative_to(root)),entry])
                return out
        elif '2' in flags and edges:
            edges.pop()
        current=file
        line=int(m[1])
    return []


def match(work,k,entry,row,tag,root):
    path=work/'header-review'/(k+'.json')
    if path.exists():
        doc=obj(path)
        assert doc['tree']==tag
        return doc
    require_space(work)
    args=entry['arguments']
    assert args[-4]=='-o' and args[-1]==entry['file']
    source=args[-1]
    origin=(root/PLAN['assimp']['origin']).resolve()
    query=[*args[:-4],'-fsyntax-only','-Xclang','-ast-dump=json','-Xclang','-ast-dump-filter','-Xclang',QUERIED,source]
    proc=subprocess.run(query,cwd=entry['directory'],capture_output=True,timeout=180)
    assert proc.returncode==0,proc.stderr[-400:]
    ds=[x for x in stream_json(proc.stdout.decode()) if x.get('kind')=='CXXMethodDecl' and
        x.get('name')=='operator[]' and Path(x.get('loc',{}).get('file','')).resolve()==origin and
        any(y.get('kind')=='CompoundStmt' for y in x.get('inner',[]))]
    assert all(cproj('operator[]',x)==expectation('operator[]') for x in ds)
    ref=sorted({d['type']['qualType'] for d in ds if d['type']['qualType'] in SIGNATURES})
    result=dict(tree=tag,reference=ref,command=sig(query),exit=proc.returncode,output=sha(proc.stdout))
    data=batch_file(work,'assimp',row)
    assert sha(data)==tag
    present=[]
    if b'color4.inl' in data:
        defs=relevant(json.loads(data),'assimp',root)
        for d in defs:
            ty=d['_meta']['clang'].get('type')
            if ty in SIGNATURES and uproj('operator[]',d)==expectation('operator[]'):present.append(ty)
    result['observed']=sorted(set(present))
    result['anyLocation']=b'color4.inl' in data
    del data
    if ref:
        pp=[*args[:-4],'-E',source]
        text=subprocess.run(pp,cwd=entry['directory'],capture_output=True,timeout=150,check=True).stdout
        result.update(markers=chain(text.decode(errors='replace'),origin,root),expanded=sha(text),preprocess=sig(pp))
        assert result['markers']
    save(path,result)
    return result


def totals(data):
    ref=[x for x in data.values() if x['reference']]
    return dict(cpp=len(data),contain=len(ref),complete=sum(x['reference']==x['observed'] for x in ref),
        absent=sum(not x['observed'] for x in ref),both=sum(x['reference']==sorted(SIGNATURES) for x in ref),
        total=sum(len(x['reference']) for x in ref),
        hits=sum(len(set(x['reference'])&set(x['observed'])) for x in ref),
        noLocation=sum(not x['anyLocation'] for x in ref),
        inherited=sum('3' in x['markers'][-1][4] for x in ref),
        angleEdge=sum(any('3' in step[4] and '<assimp/' in step[2] for step in x['markers']) for x in ref))


def run(work,jobs):
    base=work/'receipts/assimp'
    meta,cmds=verify(base)
    root=Path(meta['root'])
    assert digest(root/PLAN['assimp']['origin'])==meta['files'][PLAN['assimp']['origin']]
    raw=obj(base/'export.json')['outputs']
    rows=obj(base/'manifest.json')['results']
    (work/'header-review').mkdir(exist_ok=True)
    data={}
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        tasks={}
        for row in rows:
            k=row['entryId']
            if cmds[k]['file'].endswith('.c'):continue
            tasks[pool.submit(match,work,k,cmds[k],row,raw[k][1],root)]=k
        for i,task in enumerate(as_completed(tasks),1):
            data[tasks[task]]=task.result()
            if i%20==0:print('checked',i,len(tasks),flush=True)
    save(base/'header-sites.json',dict(totals=totals(data),units=data))
    print(totals(data))


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('--jobs',type=int,default=2)
    a=p.parse_args()
    run(a.work.resolve(),a.jobs)
