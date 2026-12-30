"""Independent structural presence census using a full Clang JSON stream for each TU."""
import argparse
from collections import Counter
from compression import zstd
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import time

from scope import HERE, PLAN, digest, obj, verify, snapshot, save, sha, sig, require_space
from inspect_trees import batch_file
from project import nodes

KEYS=('definition','return','assignment','increment','call')


def compile_reader(work):
    source=HERE/'clang_sites.cpp'
    includes=work/'srcset/assimp/src/contrib/rapidjson/include'
    compiler=os.environ.get('CXX','clang++')
    cmd=[compiler,'-std=c++17','-O3','-DNDEBUG','-isystem',str(includes),str(source),'-o',str(work/'clang-sites')]
    subprocess.run(cmd,check=True)
    save(work/'receipts'/'reader.json',dict(command=cmd,binary=digest(work/'clang-sites'),source=digest(source),
         includes=sig({str(p.relative_to(includes)):digest(p) for p in sorted(includes.rglob('*.h'))})))
    smoke(work)


def run_reader(work,folder,file,args):
    with TemporaryDirectory(dir=work) as tmp:
        err=Path(tmp)/'err'
        cmd=[*args,'-fsyntax-only','-Xclang','-ast-dump=json',file]
        with err.open('wb') as stderr:
            with subprocess.Popen(cmd,cwd=folder,stdout=subprocess.PIPE,stderr=stderr) as p:
                try:
                    q=subprocess.run([str(work/'clang-sites'),file],stdin=p.stdout,capture_output=True,timeout=360)
                finally:
                    p.stdout.close()
                code=p.wait(timeout=60)
        if code or q.returncode:
            raise RuntimeError([cmd,code,q.returncode,err.read_text()[-600:],q.stderr[-320:]])
        matches=[]
        for row in q.stdout.decode().splitlines():
            kind,line,detail=row.split('\t')
            assert kind in KEYS and detail and int(line)>0
            matches.append((kind,int(line),detail))
        assert matches==sorted(set(matches))
        return matches,dict(compiler=code,reader=q.returncode,reference=sha(q.stdout),stderr=digest(err),command=sig(cmd))


def smoke(work):
    with TemporaryDirectory(dir=work) as tmp:
        path=Path(tmp);source=path/'probe.cpp'
        (path/'mock.h').write_text('inline int inc(int x){x++; return x;}\n#define ALTER(x) ((x)++)\n')
        source.write_text('#include "mock.h"\nint read(int x) {\n  ++x;\n  x = inc(x);\n  x--;\n  x += 3;\n  ALTER(x);\n  return x;\n}\n')
        ref,_=run_reader(work,path,str(source),[os.environ.get('CXX','clang++'),'-std=c++17'])
        assert ref==sorted([('definition',2,'read'),('increment',3,'pre++'),('assignment',4,'='),
            ('call',4,'inc'),('increment',5,'post--'),('assignment',6,'+='),('return',8,'return')]),ref


def uast_sites(t,file):
    result=set()
    for x in nodes(t):
        key=x.get('type')
        if key not in ('FunctionDefinition','AssignmentExpression','UnaryExpression','ReturnStatement','CallExpression'):
            continue
        m=x.get('_meta') or {}
        loc=m.get('originalLocation') or {}
        if loc.get('sourcefile')!=file or loc.get('physicalFile',file)!=file:continue
        line=(loc.get('start') or {}).get('line')
        if not line:continue
        clang=(m.get('clang') or {}).get('kind')
        op=x.get('operator')
        if key=='FunctionDefinition' and x.get('body'):
            name=(x.get('id') or {}).get('name')
            if name:result.add(('definition',line,name))
        elif key=='ReturnStatement' and clang=='ReturnStmt':
            result.add(('return',line,'return'))
        elif key=='AssignmentExpression' and clang in ('BinaryOperator','CompoundAssignOperator') and op:
            result.add(('assignment',line,op))
        elif key=='UnaryExpression' and clang=='UnaryOperator' and op in ('++','--') and isinstance(x.get('isSuffix'),bool):
            result.add(('increment',line,('post' if x['isSuffix'] else 'pre')+op))
        elif key=='CallExpression' and clang=='CallExpr':
            name=(x.get('callee') or {}).get('name')
            if name:result.add(('call',line,name))
    return sorted(result)


def one(work,name,entry,cmd,raw_sha,reader_id):
    key=entry['entryId']
    dst=work/'census'/name/(key+'.zst')
    if dst.exists():
        record=json.loads(zstd.decompress(dst.read_bytes()))
        assert record['readerId']==reader_id and record['sourceSHA']==digest(cmd['file']) and record['tree']==raw_sha
        return
    require_space(work)
    assert cmd['arguments'][-4]=='-o' and cmd['arguments'][-2:]==['-c',cmd['file']]
    ref,log=run_reader(work,cmd['directory'],cmd['file'],cmd['arguments'][:-4])
    measured=[]
    if raw_sha:
        data=batch_file(work,name,entry)
        assert sha(data)==raw_sha
        tree=json.loads(data)
        del data
        measured=uast_sites(tree,cmd['file'])
    valid=dict(readerId=reader_id,sourceSHA=digest(cmd['file']),tree=raw_sha,run=log,clang=ref,uast=measured)
    raw=json.dumps(valid,ensure_ascii=False,separators=(',',':')).encode()
    pending=dst.with_suffix('.pending')
    pending.write_bytes(zstd.compress(raw,level=7))
    assert zstd.decompress(pending.read_bytes())==raw
    pending.replace(dst)


def aggregate(work,box,keyname,rows):
    table={}
    for row in rows:
        key=row['entryId']
        table[key]=json.loads(zstd.decompress((work/'census'/keyname/(key+'.zst')).read_bytes()))
    data=json.dumps(table,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()
    (box/'census.json.zst').write_bytes(zstd.compress(data,level=11))
    assert zstd.decompress((box/'census.json.zst').read_bytes())==data
    print(keyname,{k:[sum(sum(tuple(a) in setu and a[0]==k for a in v['clang']) for v,setu in [(r,set(map(tuple,r['uast']))) for r in table.values()]),
                        sum(a[0]==k for r in table.values() for a in r['clang'])] for k in KEYS},flush=True)


def run(work,name,jobs):
    record=obj(work/'receipts/reader.json')
    assert digest(work/'clang-sites')==record['binary'] and digest(HERE/'clang_sites.cpp')==record['source']
    folder=work/'receipts'/name
    meta,entries=verify(folder)
    keyname='jolt-compat' if name=='jolt' else name
    source=folder/'compat' if name=='jolt' else folder
    rows=obj(source/'manifest.json')['results']
    raw=obj(source/'export.json')['outputs']
    assert len(rows)==len(entries)
    (work/'census'/keyname).mkdir(exist_ok=True,parents=True)
    started=time.monotonic()
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        tasks=[]
        for row in rows:
            key=row['entryId']
            assert key in entries and key in raw
            tasks.append(pool.submit(one,work,keyname,row,entries[key],raw[key][1],record['binary']))
        for i,task in enumerate(as_completed(tasks),1):
            task.result()
            if i%25==0 or i==len(tasks):
                print(name,i,len(tasks),round(time.monotonic()-started,1),'s',flush=True)
    assert snapshot(Path(meta['root']),obj(folder/'target.json'))==meta['files']
    aggregate(work,source,keyname,rows)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('names',choices=PLAN,nargs='+')
    p.add_argument('--build',action='store_true')
    p.add_argument('--jobs',type=int,choices=range(1,7),default=2)
    a=p.parse_args()
    if a.build:compile_reader(a.work.resolve())
    for n in a.names:
        run(a.work.resolve(),n,a.jobs)
