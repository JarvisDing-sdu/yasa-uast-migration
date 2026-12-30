"""Extract filtered Clang declarations and preprocessor text with the original target flags."""
import argparse
from collections import Counter
from compression import zstd
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from scope import PLAN, verify, save, obj, require_space, digest, sha
from samples import select_origin

FILTERS={'libxmp':['CAN_READ','mgetc'],'sndfile':['uc2s_array','sc2s_array'],
         'hdf5':['H5VM_vector_inc','H5VM_vector_reduce_product'],'openal':['clampi','maxi','mini'],
         'jolt':['JPH::Square','JPH::Cubed'],'assimp':['aiColor4t::operator[]']}


def raw_nodes(x):
    yield x
    for child in x.get('inner',[]):
        yield from raw_nodes(child)


def stream_json(raw):
    decoder=json.JSONDecoder()
    start=0
    space=re.compile(r'\s*')
    while True:
        start=space.match(raw,start).end()
        if start==len(raw):return
        value,start=decoder.raw_decode(raw,start)
        yield value


def extract(raw,filename):
    filename=Path(filename).resolve()
    ln=0
    use=False
    hits=[]
    for i,line in enumerate(raw.decode(errors='replace').splitlines(),1):
        m=re.match(r'^# (\d+) "([^"]+)"',line)
        if m:
            ln=int(m[1])
            use=Path(m[2]).name==filename.name and Path(m[2]).resolve()==filename
            continue
        if use and line.strip():
            hits.append((i,ln,line))
        ln+=1
    return hits


def obtain(work,name):
    require_space(work)
    dest=work/'receipts'/name
    key,item,root,compiler=select_origin(dest,name)
    origin=root/PLAN[name]['origin']
    folder=dest/'anchor'
    folder.mkdir(exist_ok=True)
    meta=dict(key=key,source=str(origin),originSHA=digest(origin),calls=[])
    for i,query in enumerate([None,*FILTERS[name]]):
        flags=['-E'] if not query else ['-fsyntax-only','-Xclang','-ast-dump=json','-Xclang','-ast-dump-filter','-Xclang',query]
        argv=[*compiler,*flags,item['file']]
        p=subprocess.run(argv,cwd=item['directory'],capture_output=True,timeout=180)
        assert p.returncode==0,p.stderr[-800:]
        r=dict(command=argv,exit=p.returncode,output=sha(p.stdout),bytes=len(p.stdout),
               stderr=p.stderr.decode(errors='replace')[-900:],filter=query)
        meta['calls'].append(r)
        if not query:
            rows=extract(p.stdout,origin)
            r['lines']=len(rows)
            save(folder/'expanded.json',rows)
            print(name,'expanded',len(rows))
            continue
        raw=p.stdout.decode()
        ds=list(stream_json(raw))
        keep=[]
        for x in ds:
            loc=x.get('loc',{})
            if 'file' in loc and Path(loc['file']).resolve()==origin.resolve():
                keep.append(x)
        r['count']=len(ds)
        r['kept']=len(keep)
        blob=json.dumps(keep,separators=(',',':')).encode()
        (folder/f'clang-{i}.json.zst').write_bytes(zstd.compress(blob,level=7))
        r['keptSHA']=sha(blob)
        r['functions']=[[x.get('kind'),x.get('name'),x.get('loc',{}).get('line')] for x in keep]
        print(name,query,'matched',len(ds),len(keep),r['functions'][:4],flush=True)
    save(folder/'raw.json',meta)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('names',choices=PLAN,nargs='+')
    a=p.parse_args()
    for n in a.names:
        obtain(a.work.resolve(),n)
