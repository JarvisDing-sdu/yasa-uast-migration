"""Use the working tree's own marker decoder to classify physical lines of header bodies."""
import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from scope import HERE, PLAN, FINAL, verify, snapshot, sig, signature, require_space, obj, digest
from read_headers import store


def measure(work,engine,name):
    folder=work/'receipts'/name
    meta,commands=verify(folder)
    root=Path(meta['root'])
    assert snapshot(root,obj(folder/'target.json'))==meta['files']
    assert sig(signature(engine))==FINAL
    headers={k:v for k,v in meta['files'].items() if k not in meta['lines']}
    units=[dict(entryId=k,sourceFile=v['file'],directory=v['directory'],argv=v['arguments'],
                language='c' if v['file'].endswith('.c') else 'cpp') for k,v in commands.items()]
    out=work/'body-check'
    out.mkdir(exist_ok=True)
    target=out/(name+'-markers.json.zst')
    if target.exists():
        raise FileExistsError(target)
    script=HERE/'marker_rows.cjs'
    require_space(work)
    with TemporaryDirectory(dir=work) as tmp:
        job=dict(root=str(root),headers=headers,units=units,temp=tmp)
        run=subprocess.run(['node','--import','tsx',str(script)],input=json.dumps(job),
              cwd=engine,capture_output=True,text=True,timeout=1200)
        if run.returncode:
            raise RuntimeError(run.stderr[-1400:])
    records=[json.loads(line) for line in run.stdout.splitlines()]
    assert [s['entryId'] for s in records]==list(commands)
    assert snapshot(root,obj(folder/'target.json'))==meta['files'] and sig(signature(engine))==FINAL
    store(target,dict(version=FINAL,decoder=digest(script),scope=digest(folder/'scope.json'),
          entries={s['entryId']:s for s in records}))
    print(name,len(records),'units',sum(len(r['intervals']) for r in records),'intervals',flush=True)


if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('names',nargs='+',choices=PLAN)
    p.add_argument('--engine',type=Path,default=Path('engine'))
    a=p.parse_args()
    for n in a.names:
        measure(a.work.resolve(),a.engine.resolve(),n)
