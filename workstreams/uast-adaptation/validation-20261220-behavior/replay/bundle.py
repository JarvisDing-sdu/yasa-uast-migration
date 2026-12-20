"""An archive of inputs and measured outputs. Excludes executables and build caches."""
from io import BytesIO
from pathlib import Path, PurePosixPath
import json,sys,tarfile,re
from recheck import groups,rounds,numeric_groups,read,obj,sig
from reference import sha,digest,here
from versions import overlay,versions

class ArchivePath(PurePosixPath):
    """Map a path to bytes, never extract or execute the archive contents."""
    def __init__(self,*parts,data=None):
        super().__init__(*parts)
        self.bank=data
    def with_segments(self,*parts):
        return type(self)(*parts,data=self.bank)
    def read_bytes(self):return self.bank[str(self)]
    def read_text(self):return self.read_bytes().decode()
    def exists(self):return str(self) in self.bank

def open_archive(name):
    data={}
    total=0
    with tarfile.open(name,'r|xz') as archive:
        for m in archive:
            n=m.name
            assert m.isfile() and PurePosixPath(n).as_posix()==n and '..' not in PurePosixPath(n).parts
            assert not n.startswith('/') and n not in data
            total+=m.size
            assert 0<=m.size<32*1024**2 and total<850*1024**2 and len(data)<50000
            blob=archive.extractfile(m).read()
            assert len(blob)==m.size
            data[n]=blob
    index=json.loads(data.pop('contents.json'))
    assert {k:sha(v) for k,v in data.items()}==index
    return ArchivePath('.',data=data)

class Pack:
    def __init__(self):
        self.assets={}
    def add(self,name,source):
        name=str(name)
        assert '..' not in Path(name).parts and not Path(name).is_absolute()
        assert name not in self.assets
        self.assets[name]=source
    def include(self,root,file):
        self.add(file.relative_to(root),file)
    def dump(self,name,value):
        self.add(name,(json.dumps(value,ensure_ascii=False,indent=2)+'\n').encode())
    def save(self,dest):
        index={}
        def add(archive,name,blob):
            info=tarfile.TarInfo(name)
            info.size=len(blob)
            archive.addfile(info,BytesIO(blob))
        def sort(entry):
            # Put similar objects together to keep the compressed evidence small.
            name=Path(entry[0]).name
            return (name,entry[0])
        dest.parent.mkdir(parents=True,exist_ok=True)
        tmp=dest.with_suffix('.in-progress')
        with tarfile.open(tmp,'w:xz',preset=4) as archive:
            for name,source in sorted(self.assets.items(),key=sort):
                blob=source if isinstance(source,bytes) else read(source)
                index[name]=sha(blob)
                add(archive,name,blob)
            add(archive,'contents.json',(json.dumps(index,sort_keys=True)+'\n').encode())
        tmp.replace(dest)
        print(dest.name,len(index),'files',dest.stat().st_size,'bytes',flush=True)

def behavior(work,folder):
    pack=Pack()
    for name in ['versions.json','changes.patch','reference-v1.py','compare-v1.py','integer_cases-v1.py',
                 *[overlay(n) for n in versions]]:
        pack.add(name,work/name)
    for group in [*groups,'align9']:
        for p in (work/group).rglob('*'):
            if p.is_file() and p.suffix in {'.i','.ii','.c','.cpp','.h','.json'}:pack.include(work,p)
    for run,(group,_) in rounds.items():
        base=work/run
        for p in ['results.json','run.json']+(['worker.json'] if group in numeric_groups else []):
            pack.include(work,base/p)
        pack.include(work,work/(run+'.log'))
        for item in obj(base/'run.json')['selection']:
            case=base/item
            for file in case.iterdir():
                if file.is_file() and file.suffix in ('.json','.jsonl'): pack.include(work,file)
            for label in (['report'] if group in numeric_groups else ['a','b']):
                parent=case/label
                for output in ('analysis-manifest.json','callgraph.json','report.sarif'):
                    pack.include(work,parent/output)
                for unit in obj(parent/'analysis-manifest.json')['units']:
                    pack.include(work,parent/'units'/unit['unitId']/'uast.json')
    for foldername in ['older9','reg9']:
        for f in (work/foldername).rglob('*'):
            if not f.is_file() or f.suffix not in ('.c','.cpp','.json','.sarif','.h','.log'): continue
            parts=f.relative_to(work/foldername).parts
            if 'units' in parts or 'domains' in parts or f.name.endswith('.log') and f.name!='validation.log':continue
            if f.name in ('phase-timings.json','scan_summary.json'):continue
            pack.include(work,f)
    pack.add('reg3/results.json',work/'reg3/results.json')
    for log in ['extra-before','extra-after','extra9','be-ref9','be-parser9','be-analyzer9']:
        data=(work.parent/'dec20'/(log+'.log')).read_bytes()
        pack.add('tests/'+log+'.log',data.replace(str(here.parents[3]).encode(),b'$ROOT'))
    pack.save(folder/'behavior.tar.xz')

if __name__=='__main__':
    behavior(Path(sys.argv[1]).resolve(),here.parent/'evidence')
