"""Cross-version check of complete exports. Account for each new integerType, with no node removal."""
import argparse
from collections import Counter
from compression import zstd
from hashlib import sha256
from pathlib import Path
import json
import re
from readback import catalog, obj, save
from identity import roles

marker=re.compile(rb'(?<!\\)"('+roles+rb'|typeAliasDeclId)":"(0x[0-9a-f]+)"|(?<!\\)"(nativeAttemptMs|fallbackMs|totalMs)":\d+|,"integerType":"([^"]+)"')
integer=re.compile(rb'(?:const )?(?:volatile )?(?:unsigned )?(?:int|short|long|long long)')


def project_tree(data,*,new):
    view=memoryview(data)
    ids={}
    kinds=Counter()
    types=Counter()
    delta=0
    end=0
    h=sha256()
    for m in marker.finditer(data):
        role,key,timing,type_name=m.groups()
        if key==b'0x0':continue
        h.update(view[end:m.start()])
        if type_name:
            assert new and integer.fullmatch(type_name)
            start=data.rfind(b'"clang":{"kind":"',max(0,m.start()-4096),m.start())
            assert start>=0 and data[m.end()]==125
            clang=json.loads(data[start+8:m.end()+1])
            assert clang['integerType']!=clang['type']
            assert set(clang)<={'kind','type','id','mangledName','integerType'}
            kinds[clang['kind']]+=1
            types[type_name.decode()]+=1
            delta+=len(m[0])
        elif timing:h.update(b'"'+timing+b'":0')
        else:
            num=ids.setdefault(key,len(ids)+1)
            h.update(b'"'+role+b'":"@'+str(num).encode()+b'"')
        end=m.end()
    h.update(view[end:])
    return dict(hash=h.hexdigest(),ids=len(ids)),dict(kinds=kinds,types=types,bytes=delta)


def compare(root,name):
    datasets=[]
    for version in ('11','12'):
        run='refs'+version+('wide' if name=='exr' else '')
        folder=root/run/name
        datasets.append((folder,obj(folder.with_suffix('.packed.json'))))
    assert set(datasets[0][1])==set(datasets[1][1])
    records={}
    for key in sorted(datasets[0][1]):
        comparable=[]
        raw=[]
        for i,(folder,entries) in enumerate(datasets):
            rec=entries[key]
            path=folder/(key+'.json.zst')
            assert path.stat().st_size==rec['packed']
            data=zstd.decompress(path.read_bytes())
            h=sha256(data).hexdigest()
            assert len(data)==rec['bytes'] and h==rec['sha256']
            projection,additions=project_tree(data,new=bool(i))
            del data
            comparable.append(projection)
            raw.append(h)
        assert comparable[0]==comparable[1],(key,comparable)
        records[key]=dict(raw=raw,comparison=comparable,added=additions)
    return records


def tally(records,previous,current):
    assert len(records)>0 and set(records)==set(previous)==set(current)
    kinds=Counter()
    types=Counter()
    units=delta=0
    for k,r in records.items():
        assert r['raw']==[previous[k]['sha256'],current[k]['sha256']]
        left,right=r['comparison']
        assert left==right and re.fullmatch(r'[0-9a-f]{64}',left['hash']) and left['ids']>=0
        plus=r['added']
        assert all(type(n) is int and n>0 for n in [*plus['types'].values(),*plus['kinds'].values()])
        assert all(integer.fullmatch(t.encode()) for t in plus['types'])
        assert sum(plus['kinds'].values())==sum(plus['types'].values())
        assert plus['bytes']==sum(len(',"integerType":"'+t+'"')*n for t,n in plus['types'].items())
        kinds.update(plus['kinds'])
        types.update(plus['types'])
        delta+=plus['bytes']
        units+=bool(plus['bytes'])
    return dict(checked=len(records),touched=units,count=sum(types.values()),annotation_bytes=delta,
                by_kind=dict(kinds),by_type=dict(types))


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('root',type=Path)
    cli.add_argument('output',type=Path)
    cli.add_argument('projects',nargs='+',choices=list(catalog.projects))
    args=cli.parse_args()
    args.output.mkdir(exist_ok=True)
    for name in args.projects:
        result=compare(args.root,name)
        dest=args.output/(name+'.json')
        assert not dest.exists()
        save(dest,result)
        print(name,len(result),sum(sum(x['added']['types'].values()) for x in result.values()),flush=True)
