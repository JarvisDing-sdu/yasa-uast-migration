"""Legacy regression. Use small immutable receipts so interrupted runs can be resumed."""
import argparse, os, subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
import probes
import live, compare
from recheck import sig,obj
from reference import save,digest

def run(engine,folder,batch_size=15):
    assert 1<=batch_size<=40
    folder.mkdir(exist_ok=True)
    os.environ.update(CC='clang',CXX='clang++')
    os.environ.pop('VALUE_TRACE_FILE',None)
    jobs=list(live.generate())
    assert len(jobs)==303 and len({(g,n) for g,n,*_ in jobs})==len(jobs)
    signature=sig(compare.signature(engine))
    tools={prog:subprocess.check_output([prog,'--version'],text=True).splitlines()[0]
           for prog in ['clang','clang++','gcc','g++','node']}
    results=[]
    for offset in range(0,len(jobs),batch_size):
        part=jobs[offset:offset+batch_size]
        saved=folder/('batch-%03d.json'%offset)
        if saved.exists():
            receipt=obj(saved)
        else:
            with TemporaryDirectory(dir=folder) as t:
                receipt=live.run(engine,Path(t),part,['auto','off'])
            save(saved,receipt)
        assert receipt['engine']==signature and receipt['tools']==tools and receipt['observer']==digest(live.here/'observe.cjs')
        rows=receipt['passes']['auto']
        assert rows==receipt['passes']['off']
        assert [(v['group'],v['case']) for v in rows]==[(g,n) for g,n,*_ in part]
        results.extend(rows)
        print('verified',len(results),'of',len(jobs),'both modes',flush=True)
    assert sig(compare.signature(engine))==signature
    assert len(results)==303
    print('303 programs in two modes with 1818 matching native executions',flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    parser.add_argument('--engine',type=Path,default=Path('engine'))
    parser.add_argument('--batch-size',type=int,default=15)
    a=parser.parse_args()
    run(a.engine.resolve(),a.out.resolve(),a.batch_size)
