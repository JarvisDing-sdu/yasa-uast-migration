"""Use the same Clang/Engine worker with and without the read-only integer observer."""
import argparse
from collections import Counter
from compression import zstd
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import time

from scope import PLAN, FINAL, digest, obj, require_space, save, sig, signature, sha
from samples import select_origin, cases
from comparison import compare
from protocol import assess, previous, numeric
from readback import command
from audit import canonicalize


def observer(work,engine,version):
    out=work/('observer-'+version[:12])
    marker=work/'receipts'/('worker-'+version[:12]+'.json')
    source=signature(engine)
    assert sig(source)==version
    if not out.exists():
        numeric.prepare(engine,out)
        (out/numeric.observer).write_text(previous.checked_observer())
    instrument=signature(out)
    assert sorted(source)==sorted(instrument)
    assert [k for k in source if instrument[k]!=source[k]]==[str(numeric.worker)]
    original=(engine/numeric.worker).read_text()
    assert (out/numeric.worker).read_text()==original.replace(numeric.entry,numeric.entry+'\n'+numeric.hook)
    assert (out/numeric.observer).read_text()==previous.checked_observer()
    data=dict(version=version,observer=digest(out/numeric.observer),worker=digest(out/numeric.worker),
              baseWorker=digest(engine/numeric.worker),observed=sig(instrument))
    if marker.exists():
        assert obj(marker)==data
    else:
        save(marker,data)
    return out


def check(md,tree,cg,sarif,target,file,raw_hashes):
    assert md['sourcePath']==str(file.parent) and md['language']=='c-cpp' and md['astBackend']=='clang'
    u,=md['units']
    assert u['sourceFile']==str(file)
    assert tree['type']=='CompileUnit'
    assert not (md['unselected'] or md['uncoveredSources'])
    del md['started'],md['finished']
    for k in ('nativeAttemptMs','fallbackMs','totalMs'):
        u['frontend'].pop(k,None)
    keys=('manifest','tree','graph','sarif')
    hashes=[sig(md),*map(sig,canonicalize([tree,cg,sarif],target))]
    return dict(canonical=dict(zip(keys,hashes)),raw=raw_hashes,stage=md['status'],
                frontend=u['frontend'],gaps=tree['_meta']['clangBackend']['unsupported'],
                parse=len(tree['_meta'].get('parseErrors',[])),details=dict(Counter(d['code'] for d in u['diagnostics'])))


def summarize(expected,log,file):
    result=assess(dict(expected=expected),log,str(file))
    points=[]
    for line,ref in expected:
        values=[v for k,v in result['actual'] if k==line]
        if not values: status='missing'
        elif len(values)!=1: status='repeated'
        elif values[0] is None: status='unknown'
        elif values==[ref]: status='exact'
        elif set(ref).issubset(values[0]): status='extra'
        elif len(values[0])==1: status='wrong'
        else: status='excluded'
        points.append(dict(line=line,reference=ref,seen=values,status=status))
    result.update(points=points,other=[r for r in result['actual'] if r[0] not in dict(expected)])
    return result


def invoke(work,folder,mode,label,engine):
    spec=obj(folder/'input.json')
    main=folder/('main.'+spec['lang'])
    assert digest(main)==spec['source']
    out=folder/mode/label
    if (out/'result.json').exists():
        return obj(out/'result.json')
    out.mkdir(exist_ok=True,parents=True)
    trace=out/'measure.jsonl'
    assert not trace.exists()
    env=dict(os.environ,TMPDIR=str(work))
    env.pop('VALUE_TRACE_FILE',None)
    if label=='observed':
        env['VALUE_TRACE_FILE']=str(trace)
    require_space(work)
    with TemporaryDirectory(dir=work) as temp:
        report=Path(temp)/'report'
        cmd=command(main,folder,mode,report)
        begin=time.monotonic()
        proc=subprocess.run(cmd,cwd=engine,env=env,capture_output=True,timeout=360)
        status=dict(command=cmd,code=proc.returncode,wall=round(time.monotonic()-begin,3),
                    stdout=proc.stdout.decode(errors='replace')[-1600:],stderr=proc.stderr.decode(errors='replace')[-1600:])
        save(out/'request.json',status)
        man=report/'analysis-manifest.json'
        if not man.exists():
            raise RuntimeError(status)
        (out/'analysis-manifest.json').write_bytes(man.read_bytes())
        md=obj(man)
        u,=md['units']
        paths=[man,report/'units'/u['unitId']/'uast.json',report/'callgraph.json',report/'report.sarif']
        hashes=[digest(path) for path in paths]
        info=check(md,*map(obj,paths[1:]),report,main,hashes)
        # Small compressed outputs can be audited without a running YASA installation.
        for p in paths[1:]:
            blob=p.read_bytes()
            dest=out/(p.name+'.zst')
            dest.write_bytes(zstd.compress(blob,level=5))
            assert zstd.decompress(dest.read_bytes())==blob
        if label=='observed':
            info['assessment']=summarize(spec['expected'],numeric.decode(trace),main)
        else:
            assert not trace.exists()
        save(out/'result.json',info)
    return info


def run(work,engine,name,mode,only=None):
    folder=work/'receipts'/name
    original,version,_,_=compare(engine,work,name,name=='jolt')
    variant=observer(work,original,version)
    _,_,root,_=select_origin(folder,name)
    for label,*_ in cases(name,root):
        if only and label not in only:continue
        sample=folder/'samples'/label
        reference=obj(sample/'native.json')
        assert len(reference)==2 and all(r['exit']==0 and r['result']==0 for r in reference)
        control=invoke(work,sample,mode,'control',original)
        obs=invoke(work,sample,mode,'observed',variant)
        equal=control['canonical']==obs['canonical']
        result=obs['assessment']
        print(mode,name,label,'same',equal,obs['stage'],obs['frontend'].get('actual'),
              [c['status'] for c in result['points']],result['actual'],flush=True)
    assert sig(signature(original))==version
    observer(work,original,version)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('names',choices=PLAN,nargs='+')
    p.add_argument('--mode',default='auto',choices=['auto','off'])
    p.add_argument('--only',nargs='+')
    p.add_argument('--engine',type=Path,default=Path('engine'))
    a=p.parse_args()
    for n in a.names:
        run(a.work.resolve(),a.engine.resolve(),n,a.mode,a.only)
