"""Revisit both fixed OpenSubdiv sets without changing their prior measurements."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from readback import catalog, digest, numeric, obj, save, sha, sig, signature
import experiment
import permutation
from measure import paired
from bundle import open_archive


def replay(engine, inputs, output, module, jobs):
    plan = obj(inputs/'plan.json')
    name = 'r8' if module is experiment else 'permutation'
    old = open_archive(experiment.here/'evidence'/(name+'.tar.xz'))/'drivers'
    for file in ('plan.json','reference.json','output.c'):
        assert digest(inputs/file)==digest(old/file)
    assert digest(inputs/'plan.json')==obj(inputs/'reference.json')['plan']
    assert plan['generator']==digest(Path(module.__file__))
    assert plan['cases']=={n:item for n,_,item in module.drivers()}
    assert digest(inputs/'output.c')==plan['support']==sha(numeric.helper.encode())
    code=signature(engine)
    output.mkdir()
    save(output/'plan.json',plan)
    print('Rechecking',name,sig(code),flush=True)
    with TemporaryDirectory(dir=output) as tmp:
        copy=Path(tmp)/'engine'
        worker=numeric.prepare(engine,copy)
        save(output/'worker.json',worker)
        def task(case):
            mode,n,item=case
            src=inputs/n
            for f,h in plan['headers'].items():
                assert digest(src/'opensubdiv'/f)==h
            assert digest(src/'main.cpp')==item['sha']
            dest=output/mode/n
            paired(src/'main.cpp',n,item,dest,mode,engine,copy)
            r=obj(dest/'observed/result.json')
            assert r['ordered'] and r['actual']==item['expected'],(mode,n)
            unit,=obj(dest/'observed/report/analysis-manifest.json')['units']
            tree=obj(dest/'observed/report/units'/unit['unitId']/'uast.json')
            print('remaining',mode,n,tree['_meta']['clangBackend']['unsupported'],flush=True)
        for mode in catalog.modes:
            (output/mode).mkdir()
            with ThreadPoolExecutor(jobs) as pool:
                list(pool.map(task,[(mode,n,item) for n,item in plan['cases'].items()]))
        assert signature(copy)=={**code,str(numeric.worker):worker['observedWorker']}
        assert worker['observer']==digest(copy/numeric.observer)
    assert signature(engine)==code


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('drivers',type=Path)
    cli.add_argument('controls',type=Path)
    cli.add_argument('output',type=Path)
    cli.add_argument('--engine',type=Path,default=Path('engine'))
    cli.add_argument('--jobs',type=int,choices=(1,2,3),default=2)
    a=cli.parse_args()
    a.output.mkdir()
    for source,module,subfolder in [(a.drivers,experiment,'primary'),(a.controls,permutation,'controls')]:
        replay(a.engine.resolve(),source.resolve(),a.output.resolve()/subfolder,module,a.jobs)
