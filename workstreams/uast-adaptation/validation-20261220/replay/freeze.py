"""Verify selected target objects independently before dumping."""
from pathlib import Path
from collections import Counter
from hashlib import sha256
import os, sys, json

if not __debug__:
    raise RuntimeError('assertions required')
here = Path(__file__).resolve().parent
prev = here.parents[1] / 'validation-20261219-perf/replay'
sys.path.insert(0, str(prev))
from check_projects import entry_id, digest, D

def inputs(p):
    b = D / (p+'-build')
    files = [b / f for f in ('target.json','compile_commands.all.json','compile_commands.json')]
    target, complete, db = [json.loads(f.read_bytes()) for f in files]
    def obj(row):
        return (Path(row['directory']) / row['output']).resolve(strict=True)
    objs = {obj(r) for r in target if r.get('output','').endswith('.o')}
    selected = [r for r in complete if (Path(r['directory'])/r['output']).resolve() in objs]
    assert len(objs) == len(selected) and {obj(r) for r in selected} == objs
    assert db and [r for r in selected if Path(r['file']).suffix not in ['.S','.s']] == db
    ids = {entry_id(r): r for r in db}
    assert len(ids)==len(db)
    src = {str(Path(r['file']).relative_to(D)): digest(Path(r['file'])) for r in db}
    return dict(inputs={f.name:digest(f) for f in files}, nodes=len(objs), files=src, entries=list(ids),
                suffixes=dict(Counter(Path(r['file']).suffix for r in db)), archive=digest(D/(p+'.tar.gz')))

if __name__ == '__main__':
    dest = Path(sys.argv[1])
    group = {p:inputs(p) for p in sys.argv[2:]}
    assert group
    with dest.open('x') as out:
        json.dump(dict(witness=digest(here/'expect.md'),projects=group),out,indent=2)
    print(digest(dest), {p:a['suffixes'] for p,a in group.items()})
