"""Run the normal driver and a disposable observation worker against the same sources."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from freeze import HERE,digest,numeric,obj,room,save,signature,sig
from readback import command,identifiers
from receipts import check_invocation
from paths import assess


def checked_observer():
    # Reject unresolved symbols that borrow a literal property key.
    code=(HERE.parent.parent/'validation-20261220-references/replay/observe-set.cjs').read_text()
    needle="v?.type === 'Literal' && Number.isSafeInteger(v.value)"
    assert code.count(needle)==1
    return code.replace(needle,"v?.vtype === 'primitive' && "+needle)


def prepare(folder,file,name,item):
    folder.mkdir()
    args=['clang' if item['lang']=='c' else 'clang++',numeric.standard(item['lang']),*item['options'],'-c',str(file)]
    entry=dict(directory=str(file.parent),file=str(file),arguments=args)
    save(folder/'compile_commands.json',[entry])
    save(folder/'profile.json',dict(version=1,profileId=name,units=[dict(entryId=identifiers(entry),domainId=name)]))
    save(folder/'rules.json',[dict(checkerIds=['taint_flow_c_cpp_input'],sources={},sinks={})])


def run_single(job):
    dest,src,name,item,engine,worker,mode,paired=job
    room(dest)
    file=src/name/('main.'+item['lang'])
    assert digest(file)==item['sha']
    folder=dest/mode/name
    prepare(folder,file,name,item)
    saved=None
    for label,cwd in [('observed',worker),('control',engine)][:2 if paired else 1]:
        base=folder/label
        base.mkdir()
        report=base/'report'
        trace=base/'measure.jsonl'
        env=dict(os.environ)
        env.pop('VALUE_TRACE_FILE',None)
        if label=='observed':env['VALUE_TRACE_FILE']=str(trace)
        cmd=command(file,folder,mode,report)
        with (base/'log').open('x') as log:
            result=subprocess.run(cmd,cwd=cwd,env=env,stdout=log,stderr=log,timeout=180)
        save(base/'request.json',dict(command=cmd,returncode=result.returncode))
        assert result.returncode in (0,2),(name,mode,label,(base/'log').read_text()[-500:])
        manifest = obj(report/'analysis-manifest.json')
        if manifest.get('status') not in ('partial','complete'):
            raise RuntimeError((name,mode,label,manifest.get('status'),(base/'log').read_text()[-500:]))
        checks=check_invocation(folder,label,name,item,mode,item['options'])
        assert trace.exists()==(label=='observed'),name
        if label=='observed':
            saved=checks
            row=assess(item,numeric.decode(trace),str(file))
            assert row['ordered'],name
            save(base/'result.json',row)
            print(mode,name,'mismatches',len(row['wrong']),[v for _,v in row['actual']],checks[2],flush=True)
        else:
            assert saved==checks,(name,mode,label)
        # Drop only regenerated compiler scratch, never the UAST or observation logs.
        unit,=obj(report/'analysis-manifest.json')['units']
        unitpath=report/'units'/unit['unitId']
        for rel in ('compiler-ast.json','unit.i','unit.ii','source-map.json','declarations.json','project.txt',
                    'prepared.json','native/tree.json','native/metadata.json'):
            path=unitpath/rel
            if path.is_file() and path.stat().st_size>200000 and path.resolve().is_relative_to(report.resolve()) and not path.is_symlink():
                path.unlink()
    assert digest(file)==item['sha']
    return name,row


def run(src,dest,engine,modes,jobs,paired,only):
    plan=obj(src/'plan.json')
    assert obj(src/'reference.json')['plan']==digest(src/'plan.json')
    code=signature(engine)
    print('engine',sig(code),flush=True)
    dest.mkdir()
    names=only or list(plan['cases'])
    assert names and len(names)==len(set(names))
    with TemporaryDirectory(dir=dest) as tmp:
        worker=Path(tmp)/'engine'
        stamp=numeric.prepare(engine,worker)
        (worker/numeric.observer).write_text(checked_observer())
        stamp['observer']=digest(worker/numeric.observer)
        save(dest/'worker.json',stamp)
        save(dest/'run.json',dict(plan=digest(src/'plan.json'),modes=modes,paired=paired,selection=names))
        for mode in modes:
            (dest/mode).mkdir()
            commands=[(dest,src,n,plan['cases'][n],engine,worker,mode,paired) for n in names]
            with ThreadPoolExecutor(max_workers=jobs) as tp:
                rows=dict(tp.map(run_single,commands))
            save(dest/(mode+'.json'),rows)
            print(mode,'total mismatches',sum(len(row['wrong']) for row in rows.values()),'of',sum(len(row['actual']) for row in rows.values()),flush=True)
        assert signature(worker)=={**code,str(numeric.worker):stamp['observedWorker']}
        assert digest(worker/numeric.observer)==stamp['observer']
    assert code==signature(engine)


if __name__=='__main__':
    if not __debug__:raise SystemExit('Assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('src',type=Path)
    p.add_argument('dest',type=Path)
    p.add_argument('--engine',default=Path('engine'),type=Path)
    p.add_argument('--mode',choices=['auto','off'],action='append')
    p.add_argument('--jobs',default=2,type=int,choices=range(1,5))
    p.add_argument('--explore',action='store_true')
    p.add_argument('--only',nargs='+')
    a=p.parse_args()
    run(a.src.resolve(),a.dest.resolve(),a.engine.resolve(),a.mode or ['auto','off'],a.jobs,not a.explore,a.only)
