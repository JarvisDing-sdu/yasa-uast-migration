"""Run against a new source digest, with the same CMake targets and validation code."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import argparse
import json
import os
import shutil
import sys

HERE = Path(__file__).resolve().parent
PRIOR = HERE.parents[1]/'validation-20261221-new-projects'/'replay'
sys.path.insert(0, str(PRIOR))
import scope
from scope import PLAN, sig, signature, obj, save, digest, snapshot, require_space
# The previous runner binds all dependent modules to the version at import.
# Only rebind it in this process, before those imports. Both trees are checked
# independently and recorded. No modified copy of the extractor is used.
BEFORE = scope.FINAL
AFTER = 'f20b4d48bd81623583d2d17a0e259ced40f92f6c23af8da9c3c48db1b7f35f07'
scope.FINAL = AFTER
from export import export
from inspect_trees import go
import read_headers
import census
from compression import zstd


def init(work, original, engine):
    before = signature(original)
    after = signature(engine)
    assert sig(before) == BEFORE and sig(after) == AFTER and set(before) == set(after)
    changed = sorted(k for k in before if before[k] != after[k])
    assert changed and all(k.startswith('src/') for k in changed)
    assert not (work/'before').exists()
    notes = dict(before=BEFORE, after=AFTER, changed=changed, old=before, new=after)
    save(work/'versions.json', notes)
    dest = work/'candidate'
    dest.mkdir()
    for k in ['tsconfig.json','package.json']:
        shutil.copyfile(engine/k,dest/k)
    for k in ['native', 'node_modules', 'deps', 'resource']:
        (dest/k).symlink_to((engine/k).resolve(strict=True), target_is_directory=True)
    shutil.copytree(engine/'src',dest/'src')
    assert signature(dest) == after
    prior = work/'before'/'receipts'
    prior.parent.mkdir()
    (work/'receipts').rename(prior)
    for name in PLAN:
        scope.prepare(work, dest, name)
        base = work/'receipts'/name
        m, _ = scope.verify(base)
        assert {**m, 'engine':BEFORE} == obj(prior/name/'scope.json')
        if (prior/name/'samples').exists():
            shutil.copytree(prior/name/'samples',base/'samples',ignore=shutil.ignore_patterns('auto','off'))
    if (prior/'controls').exists():
        shutil.copytree(prior/'controls',work/'receipts'/'controls',
                        ignore=shutil.ignore_patterns('auto','off','results.json','dump-*.json','dump.json'))
    census.compile_reader(work)
    (work/'body-check').mkdir()
    save(work/'body-check'/'reader.json',read_headers.compile_reader(work))
    read_headers.smoke(work)
    print('Verified inputs, prepared', len(changed), 'changed source files', AFTER)


def match(work, name, jobs):
    base = work/'receipts'/name
    meta, commands = scope.verify(base)
    root = Path(meta['root'])
    assert snapshot(root, obj(base/'target.json')) == meta['files']
    body = work/'body-check'/name
    body.mkdir(parents=True,exist_ok=True)
    (work/'census'/name).mkdir(parents=True,exist_ok=True)
    reader = obj(work/'body-check'/'reader.json')['binary']
    main = obj(work/'receipts'/'reader.json')['binary']
    assert reader == digest(work/'header-bodies') and main == digest(work/'clang-sites')
    headers = set(meta['files']) - set(meta['lines'])
    raw = obj(base/'export.json')['outputs']
    rows = obj(base/'manifest.json')['results']
    assert set(raw) == {row['entryId'] for row in rows} == set(commands)

    def check(row):
        key = row['entryId']
        census.one(work,name,row,commands[key],raw[key][1],main)
        read_headers.inspect(work,name,root,headers,row,commands[key],raw[key][1],reader)

    with ThreadPoolExecutor(jobs) as pool:
        for i, task in enumerate(as_completed([pool.submit(check,r) for r in rows]),1):
            task.result()
            if i%25 == 0 or i == len(rows):
                print('compare',name,i,len(rows),flush=True)
    assert snapshot(root,obj(base/'target.json')) == meta['files']
    census.aggregate(work,base,name,rows)
    header_data = {k: json.loads(zstd.decompress((body/(k+'.zst')).read_bytes())) for k in sorted(commands)}
    read_headers.store(base/'headers.json.zst',header_data)


def main():
    if not __debug__:
        raise SystemExit('assertions required')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work',type=Path)
    parser.add_argument('action',choices=['prepare','export','check','single','match','batch'])
    parser.add_argument('names', nargs='*')
    parser.add_argument('--jobs',type=int,default=3,choices=range(1,7))
    parser.add_argument('--engine',type=Path,default=Path('engine'))
    parser.add_argument('--original',type=Path)
    args = parser.parse_args()
    work = args.work.resolve()
    os.environ['TMPDIR'] = str(work)
    require_space(work)
    if args.action == 'prepare':
        init(work,(args.original or work/'original').resolve(),args.engine.resolve())
        return
    engine = work/'candidate'
    assert sig(signature(engine)) == AFTER
    for name in args.names or PLAN:
        assert name in PLAN
        require_space(work)
        if args.action in ('export','batch'):
            export(work,engine,name,args.jobs)
        if args.action in ('check','batch'):
            go(work,engine,name,'check',args.jobs)
        if args.action == 'single':
            go(work,engine,name,'single',args.jobs)
        if args.action == 'match':
            match(work,name,args.jobs)
    assert sig(signature(engine)) == AFTER


if __name__ == '__main__':
    main()
