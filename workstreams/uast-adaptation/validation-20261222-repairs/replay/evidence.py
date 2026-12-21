"""Keep raw paired observations and structural receipts, without vendoring the six libraries."""
from pathlib import Path
import argparse
import difflib
import shutil
import subprocess
from tempfile import TemporaryDirectory

from benchmark import HERE, PRIOR, PLAN, BEFORE, AFTER, obj, save, digest, signature, sig
from capture import BUNDLE, Pack, open_archive
from header_report import HEADERS

DEST = HERE.parent/'evidence'
BAGS = ['before','project-c','project-cpp','control','trees']
TESTS = ['analyzer/test-c-bounded-storage.ts','parser/test-source-map.ts',
         'parser/test-compiler-dump.ts','parser/test-clang-uast.ts']


def collect_code(work, engine, out, tree_run):
    details = obj(tree_run/'versions.json')
    assert details['old'] == signature(work/'original') and sig(details['old']) == BEFORE
    assert details['new'] == signature(engine) and sig(details['new']) == AFTER
    changed = details['changed'] + ['test/c-family/'+p for p in TESTS]
    added = []
    tests = {}
    with TemporaryDirectory(dir=work) as tmp:
        for name in changed:
            old = work/'original'/name
            if not (work/'original/test').is_dir():
                old = work/'original'/name.removeprefix('test/')
            new = engine/name
            target = Path(tmp)/name
            if old.exists():
                target.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(old,target)
            if name.startswith('test/'):
                tests[name] = [digest(old) if old.exists() else None,digest(new)]
            lhs = old.read_text().splitlines(keepends=True) if old.exists() else []
            rhs = new.read_text().splitlines(keepends=True)
            assert lhs!=rhs and (not lhs or lhs[-1].endswith('\n')) and rhs[-1].endswith('\n')
            added.extend(difflib.unified_diff(lhs,rhs,fromfile='a/'+name if old.exists() else '/dev/null',tofile='b/'+name))
        patch = out/'engine.patch'
        patch.write_text(''.join(added))
        subprocess.run(['git','apply','--check','--whitespace=error',str(patch)],cwd=tmp,check=True)
        subprocess.run(['git','apply',str(patch)],cwd=tmp,check=True)
        assert all(digest(Path(tmp)/name) == digest(engine/name) for name in changed)
    save(out/'versions.json',dict(**details, tests=tests, incremental=digest(patch),
        prior=digest(PRIOR.parents[1]/'validation-20261221-semantics/evidence/changes.patch'),
        measurement=digest(BUNDLE),headers=digest(HEADERS)))


def add_tree(bag, root, dest):
    for f in sorted(root.rglob('*')):
        assert not f.is_symlink()
        if f.is_file():
            bag.add(Path(dest)/f.relative_to(root),f)


def collect(work, engine, out, names, tree_run):
    out.mkdir(parents=True,exist_ok=True)
    if 'code' in names:
        collect_code(work, engine, out, tree_run)
    for tag in names:
        if tag=='code':
            continue
        file = out/(tag+'.tar.xz')
        if file.exists():
            raise FileExistsError(file)
        bag = Pack()
        source = work/'receipts'
        if tag=='trees':
            source = tree_run/'receipts'
            bag.add('reader.json',source/'reader.json')
            bag.add('header-reader.json',tree_run/'body-check/reader.json')
            add_tree(bag,tree_run/'suites','suites')
            for n in PLAN:
                for k in ('scope.json','build.json','configure.log','build.log','cmake.json','target.json',
                          'export.json','export.log','manifest.json','check.json','check-trees.json',
                          'single-trees.json','identities.json','census.json.zst','headers.json.zst'):
                    bag.include(source,source/n/k)
        elif tag=='before':
            old = work/'before/receipts'
            bag.add('original/worker.json',old/('worker-'+BEFORE[:12]+'.json'))
            for n in PLAN:
                bag.add('original/'+n+'/scope.json',old/n/'scope.json')
                if n!='jolt':
                    add_tree(bag,old/n/'samples','original/'+n+'/samples')
            add_tree(bag,old/'controls','original/controls')
        elif tag=='control':
            bag.add('worker.json',source/('worker-'+AFTER[:12]+'.json'))
            bag.add('values.json',work/'values.json')
            add_tree(bag,source/'controls','controls')
            add_tree(bag,work/'extra','extra')
        else:
            for n in PLAN:
                if ('project-c' if n in ('libxmp','sndfile','hdf5') else 'project-cpp')==tag:
                    add_tree(bag,source/n/'samples',n+'/samples')
        bag.save(file)
        assert set(open_archive(file).bank)==set(bag.assets)


def open_bank(root,names=BAGS):
    bank = None
    for tag in names:
        part = open_archive(root/(tag+'.tar.xz'))
        if bank is None:
            bank = part
        else:
            assert set(bank.bank).isdisjoint(part.bank)
            bank.bank.update(part.bank)
    return bank


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('names',nargs='+',choices=['code',*BAGS])
    p.add_argument('--engine',type=Path,default=Path('engine'))
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--tree-run',type=Path,help='optional separate output area for full dumps and test logs')
    a = p.parse_args()
    collect(a.work.resolve(),a.engine.resolve(),a.out.resolve(),a.names,(a.tree_run or a.work).resolve())
