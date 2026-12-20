"""Count emitted metadata keys, not unique source constructs or correctness."""
from collections import Counter
from pathlib import Path
from hashlib import sha256
import sys, re
from recheck import obj
from reference import save

fields=('StorageReference','ReadOnlyReference','WritableReference','ReadOnlyLvalue',
        'TrivialCopy','LvalueCall','ArrayResult','IndexedReference','IntCounter','ConstructorSymbol')
token=re.compile(('"clang('+'|'.join(fields)+')":').encode())
width=max(map(len,fields))+8

def scan(blocks):
    carry=b''
    count=Counter()
    for block in blocks:
        data=carry+block
        for m in token.finditer(data):
            if m.end()>len(carry):count['clang'+m.group(1).decode()]+=1
        carry=data[-width:]
    return dict(sorted(count.items()))

def measure(file,stats):
    from compression import zstd
    total=0
    h=sha256()
    def blocks():
        nonlocal total
        with zstd.ZstdFile(file) as src:
            while data:=src.read(1024*1024):
                h.update(data)
                total+=len(data)
                yield data
    counts=scan(blocks())
    assert h.hexdigest()==stats['sha256'] and total==stats['bytes']
    return dict(counts=counts,sha256=h.hexdigest(),bytes=total)

def rounds(data):
    for p in obj(data/'dec20/scope21.json')['projects']:
        yield p,('finalexr' if p=='exr' else 'final23'),('beh9again' if p=='exr' else 'beh9real')

def measure_all(data,output):
    out={}
    for project,old,new in rounds(data):
        records={}
        for name in (old,new):
            folder=data/name/project
            raw=obj(folder.with_suffix('.packed.json'))
            records[name]={key:measure(folder/(key+'.json.zst'),r) for key,r in raw.items()}
            print(project,name,len(raw),dict(sum((Counter(x['counts']) for x in records[name].values()),Counter())),flush=True)
        assert records[old].keys()==records[new].keys()
        out[project]=records
    save(output,out)
if __name__=='__main__':measure_all(*map(Path,sys.argv[1:]))
