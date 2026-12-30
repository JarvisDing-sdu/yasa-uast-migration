"""Cross-check exported constructor writes against a separate Clang -E run.

Only the selected, locally built CMake targets use this replay. No input binary
is run. Store coordinates and hashes, not third-party code or entire UASTs.
"""
from collections import Counter
from pathlib import Path
import json,shlex,os,subprocess,re,sys
from functools import lru_cache
from reference import sha,digest,save,room
from recheck import obj,sig
from fields import scan

marker=re.compile(rb'^#\s+(\d+)\s+"([^"]+)"')

def origins(stream,want,folder):
    line=0
    file=None
    seen={}
    for i,raw in enumerate(stream.split(b'\n'),1):
        if raw.startswith(b'#') and (match:=marker.match(raw)):
            line=int(match[1])
            file=match[2].decode()
            continue
        if i in want:
            assert file and not file.startswith('<') and raw.strip()
            seen[i]=((folder/file).resolve(),line,sha(raw))
        line+=1
    assert set(seen)==want
    return seen

@lru_cache(512)
def physical(path):
    raw=path.read_bytes()
    return sha(raw),raw.split(b'\n')

def gather(folder):
    from compression import zstd
    from projects import older
    sys.path.insert(0,str(older))
    from wide import parse
    from triage import visit
    root=folder.parents[1]
    compiler=Path(os.environ['CXX'])
    records=obj(folder.with_suffix('.packed.json'))
    manifest=obj(folder/'manifest.json')
    db=document=Path(manifest['compilationDatabase'])
    assert digest(db)==folder.with_suffix('.db.sha').read_text().split()[0]
    commands={x['file']:x for x in obj(document)}
    stats={}
    for r in manifest['results']:
        room(folder)
        key=r['entryId']
        data=zstd.decompress((folder/(key+'.json.zst')).read_bytes())
        assert sha(data)==records[key]['sha256']
        counts=scan([data])
        entry=dict(counts=counts,sha256=sha(data),bytes=len(data))
        stats[key]=entry
        if b'"kind":"CXXCtorInitializer"' not in data:
            del data
            continue
        assert r['language']=='cpp'
        ast=parse(data)
        del data
        source=Path(r['sourceFile'])
        args=ast['_meta']['compilerDump']['argv']
        original=commands[str(source)]
        assert args==shlex.split(original['command'])
        assert args[-4]=='-o' and args[-2:]==['-c',str(source)] and source.is_relative_to(root)
        opts=args[1:-4]
        assert Path(args[0]).resolve()==compiler.resolve()
        for i,opt in enumerate(opts):
            assert (opt.startswith(('-D','-I','-W')) or opt in ('-O3','-fPIC','-fstack-protector-strong',
                   '-fvisibility-inlines-hidden','-fvisibility=hidden','-isystem','-std=c++14','-std=gnu++11')
                   or i>0 and opts[i-1]=='-isystem' and Path(opt).is_relative_to(root)),opt
        cwd=Path(original['directory'])
        assert cwd.resolve().is_relative_to(root)
        cmd=[str(compiler),*opts,'-x','c++','-E',str(source)]
        expanded=subprocess.check_output(cmd,cwd=cwd,timeout=100,stderr=subprocess.PIPE)
        writes=[]
        for n in visit(ast):
            meta=n.get('_meta',{})
            if n.get('type')!='AssignmentExpression' or meta.get('clang',{}).get('kind')!='CXXCtorInitializer':continue
            assert n['operator']=='=' and n['left']['object']['type']=='ThisExpression'
            assert meta['originalColumnKnown'] is False
            name=n['left']['property']['name']
            line=n['loc']['start']['line']
            loc=meta['originalLocation']
            assert loc['sourcefile']==loc['physicalFile']
            writes.append(dict(field=name,line=loc['start']['line'],file=str(Path(loc['physicalFile']).relative_to(root)),expanded=line))
        del ast
        derived=origins(expanded,{x['expanded'] for x in writes},cwd)
        for item in writes:
            actual,line,text_digest=derived[item['expanded']]
            expected=root/item['file']
            assert (actual,line)==(expected.resolve(),item['line']),(r['sourceFile'],item,actual,line)
            checksum,lines=physical(expected)
            assert 0<line<=len(lines) and lines[line-1].strip()
            item.update(fileHash=checksum,lineHash=sha(lines[line-1]),expandedLineHash=text_digest)
        entry['locations']=dict(expandedHash=sha(expanded),writes=writes)
        del expanded
    assert set(records)==set(stats)
    return stats

def summary(data,packed):
    unique=set()
    lines=set()
    sites={}
    files={}
    allcounts=Counter()
    rows=0
    units=0
    for key,stats in data.items():
        assert stats['bytes']==packed[key]['bytes'] and stats['sha256']==packed[key]['sha256']
        allcounts.update(stats['counts'])
        if 'locations' not in stats:continue
        group=stats['locations']
        assert re.fullmatch('[0-9a-f]{64}',group['expandedHash'])
        if group['writes']:units+=1
        byoffset={}
        for item in group['writes']:
            name,line,offset=item['file'],item['line'],item['expanded']
            assert not Path(name).is_absolute() and '..' not in Path(name).parts
            assert type(line) is int and line>0 and type(offset) is int and offset>0
            for k in ('lineHash','fileHash','expandedLineHash'):assert re.fullmatch('[0-9a-f]{64}',item[k])
            assert files.setdefault(name,item['fileHash'])==item['fileHash']
            assert sites.setdefault((name,line),item['lineHash'])==item['lineHash']
            assert byoffset.setdefault(offset,(name,line,item['expandedLineHash']))==(name,line,item['expandedLineHash'])
            unique.add((name,line,item['field']))
            lines.add((name,line))
            rows+=1
    return dict(units=units,occurrences=rows,files=len(files),distinctLines=len(lines),fieldLines=len(unique))

if __name__=='__main__':
    data=Path(os.environ['D']).resolve()
    output=data/'behavior/origins'
    output.mkdir(exist_ok=True)
    for label in sys.argv[1:]:
        run,project=label.split('/')
        source=data/label
        dest=output/(project+'.json')
        stats=obj(dest) if dest.exists() else gather(source)
        result=summary(stats,obj(source.with_suffix('.packed.json')))
        if not dest.exists():save(dest,stats)
        print(project,result,flush=True)
