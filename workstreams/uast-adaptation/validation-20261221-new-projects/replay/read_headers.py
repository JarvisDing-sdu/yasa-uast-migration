"""Additional validation, separate from the five main-file facts and the Assimp case study."""
import argparse
from bisect import bisect_right
from compression import zstd
from concurrent.futures import ThreadPoolExecutor, as_completed
from functools import lru_cache
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from scope import HERE, PLAN, digest, obj, verify, snapshot, save, sha, sig, require_space
from inspect_trees import batch_file, tree_info
from project import nodes


def compile_reader(work):
    includes = work/'srcset/assimp/src/contrib/rapidjson/include'
    command = [os.environ.get('CXX','clang++'),'-std=c++17','-O3','-Wall','-Wextra','-DNDEBUG',
               '-isystem',str(includes),str(HERE/'header_bodies.cpp'),'-o',str(work/'header-bodies')]
    subprocess.run(command,check=True)
    return dict(command=command,source=digest(HERE/'header_bodies.cpp'),binary=digest(work/'header-bodies'),
                includes=sig({str(p.relative_to(includes)):digest(p) for p in sorted(includes.rglob('*.h'))}))


def command(cmd):
    args=cmd['arguments']
    assert args[-4]=='-o' and args[-2:]==['-c',cmd['file']]
    return [*args[:-4],'-fsyntax-only','-Xclang','-ast-dump=json',cmd['file']]


def extract(work,root,args,folder):
    with TemporaryDirectory(dir=work) as temp:
        err=Path(temp)/'errors'
        with err.open('wb') as output, subprocess.Popen(
                args,cwd=folder,stderr=output,stdout=subprocess.PIPE) as p:
            try:
                result=subprocess.run([str(work/'header-bodies'),str(root)],stdin=p.stdout,
                                      capture_output=True,timeout=420)
            finally:
                p.stdout.close()
            code=p.wait(timeout=90)
        if code or result.returncode:
            raise RuntimeError((args,code,result.returncode,err.read_text()[-640:],result.stderr[-350:]))
        return result.stdout.decode().splitlines(),dict(compiler=code,reader=result.returncode,
            reference=sha(result.stdout),stderr=digest(err),command=sig(args))


def smoke(work):
    with TemporaryDirectory(dir=work) as tmp:
        p=Path(tmp)
        (p/'nested').mkdir()
        (p/'empty.h').write_text('struct Thing { int fn(); };\n')
        (p/'nested/outer.h').write_text(
            '#include "../empty.h"\n#pragma GCC system_header\n#include <nested/leaf.h>\n'
            'inline int a(int n) { if(n) { return n; } return 0; }\n'
            '#define BODY {return 1;}\ninline int hidden() BODY\n'
            'inline int Thing::fn() {return 5;}\n')
        (p/'nested/leaf.h').write_text(
            'template<class T> inline T id(T v) {return v;}\n'
            'inline int f(){return id(5);} inline int g(){return 3;}\n')
        main=p/'x.cpp'
        main.write_text('#include "nested/outer.h"\nint main(){return 0;}\n')
        rows,_=extract(work,p,[os.environ.get('CXX','clang++'),'-std=c++17','-I',tmp,
                        '-fsyntax-only','-Xclang','-ast-dump=json',str(main)],p)
        got=references(rows,p,{'nested/outer.h','nested/leaf.h','empty.h'})
        assert {(name,line,fn) for name,line,_,_,fn in got}=={
            ('nested/outer.h',4,'a'),('nested/outer.h',7,'fn'),('nested/leaf.h',1,'id'),
            ('nested/leaf.h',2,'f'),('nested/leaf.h',2,'g')},got


@lru_cache(maxsize=250)
def read_header(path):
    source=path.read_bytes()
    return source,[i for i,b in enumerate(source) if b==10]


@lru_cache(maxsize=16384)
def relative(file,root):
    if file and os.path.isabs(file):
        path=Path(os.path.normpath(file))
        if path.is_relative_to(root):
            return str(path.relative_to(root))


def references(rows,root,headers):
    matches=set()
    for record in rows:
        file,start,end,name=record.split('\t')
        key=relative(file,root)
        if key not in headers:
            continue
        data,breaks=read_header(root/key)
        a,b=int(start),int(end)
        if data[a:a+1]!=b'{' or data[b:b+1]!=b'}':
            raise ValueError((file,a,b,name,data[a:a+6],data[b:b+6]))
        matches.add((key,1+bisect_right(breaks,a),a,b,name))
    return sorted(matches)


def actual(tree,root,headers):
    sites=set()
    for d in nodes(tree):
        if d.get('type')!='FunctionDefinition' or not d.get('body'):
            continue
        name=(d.get('id') or {}).get('name')
        loc=((d['body'].get('_meta') or {}).get('originalLocation') or {})
        file=loc.get('sourcefile')
        key=relative(file,root)
        line=(loc.get('start') or {}).get('line')
        if key in headers and line and name and relative(loc.get('physicalFile',file),root)==key:
            sites.add((key,line,name))
    return sorted(sites)


def inspect(work,keyname,root,headers,row,cmd,raw_sha,reader):
    dst=work/'body-check'/keyname/(row['entryId']+'.zst')
    if dst.exists():
        prior=json.loads(zstd.decompress(dst.read_bytes()))
        assert prior['binary']==reader and prior['tree']==raw_sha and prior['log']['command']==sig(command(cmd))
        return
    require_space(work)
    lines,log=extract(work,root,command(cmd),cmd['directory'])
    ref=references(lines,root,headers)
    raw=batch_file(work,keyname,row)
    assert sha(raw)==raw_sha
    tree=json.loads(raw)
    assert tree['type']=='CompileUnit'
    observed=actual(tree,root,headers)
    data=dict(tree=raw_sha,binary=reader,log=log,clang=ref,uast=observed)
    if keyname.endswith('-repeat'):
        project=keyname.removesuffix('-repeat')
        data['normalized']=tree_info(raw,row,cmd,work/'receipts'/project/'target.json')['normal']
        previous=obj(work/'validated'/project/(row['entryId']+'.json'))
        assert data['normalized']==previous['normal']
    store(dst,data)


def store(path,data):
    raw=json.dumps(data,sort_keys=True,separators=(',',':')).encode()
    pending=path.with_suffix('.pending')
    pending.write_bytes(zstd.compress(raw,level=7))
    assert zstd.decompress(pending.read_bytes())==raw
    pending.replace(path)


def collect(work,name,reader,jobs):
    base=work/'receipts'/name
    meta,commands=verify(base)
    root=Path(meta['root'])
    assert snapshot(root,obj(base/'target.json'))==meta['files']
    headers=set(meta['files'])-set(meta['lines'])
    keyname=name if name!='jolt' else 'jolt-compat'
    box=base if name!='jolt' else base/'compat'
    if name in ('libxmp','sndfile','hdf5'):
        keyname=name+'-repeat'
        box=work/'body-check'/keyname
    raw=obj(box/'export.json')['outputs']
    rows=obj(box/'manifest.json')['results']
    assert {r['entryId'] for r in rows}==set(raw)==set(commands)
    folder=work/'body-check'/keyname
    folder.mkdir(parents=True,exist_ok=True)
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        tasks=[]
        for row in rows:
            key=row['entryId']
            tasks.append(pool.submit(inspect,work,keyname,root,headers,row,commands[key],raw[key][1],reader))
        for i,task in enumerate(as_completed(tasks),1):
            task.result()
            if i%40==0 or i==len(tasks):
                print(name,i,len(tasks),flush=True)
    assert snapshot(root,obj(base/'target.json'))==meta['files']
    all_data={k:json.loads(zstd.decompress((folder/(k+'.zst')).read_bytes())) for k in sorted(commands)}
    count=found=0
    for value in all_data.values():
        expected={(file,line,fn) for file,line,a,b,fn in value['clang']}
        count+=len(expected)
        found+=len(expected.intersection(map(tuple,value['uast'])))
    print(name,found,'of',count,'named bodies',flush=True)
    store(folder.parent/(keyname+'.json.zst'),all_data)


if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('names',nargs='+',choices=PLAN)
    p.add_argument('--jobs',type=int,default=2,choices=range(1,7))
    a=p.parse_args()
    work=a.work.resolve()
    folder=work/'body-check'
    folder.mkdir(exist_ok=True)
    if (folder/'reader.json').exists():
        reader=obj(folder/'reader.json')
        assert reader['binary']==digest(work/'header-bodies')
        assert reader['source']==digest(HERE/'header_bodies.cpp')
    else:
        reader=compile_reader(work)
        save(folder/'reader.json',reader)
    smoke(work)
    for name in a.names:
        collect(work,name,reader['binary'],a.jobs)
