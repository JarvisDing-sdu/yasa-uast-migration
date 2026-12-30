"""Bundle only finished R9 validation runs, keeping the failed attempts separate."""
import argparse
from pathlib import Path
from experiment import catalog, digest, here, obj
from bundle import Pack
from package import dump_bundle, trials

root = catalog.root.parents[2]


def logs(pack, work, *files):
    for name in files:
        blob = (work / name).read_bytes().replace(str(root).encode(), b'$ROOT')
        pack.add('logs/' + name, blob)


def projects(work, out):
    folder = work.parent
    pack = Pack()
    pack.add('scope.json', folder / 'dec20/scope21.json')
    for batch in ('refs9', 'refs9quota', 'refs9wide'):
        for f in ('inputs.sha', 'mapper.sha'):
            pack.include(folder, folder / batch / f)
    for f in ('exr/manifest.json', 'exr.log', 'exr.time', 'exr.db.sha'):
        pack.include(folder, folder / 'refs9quota' / f)
    for name in catalog.projects:
        batch = 'refs9wide' if name == 'exr' else 'refs9'
        old = 'beh10serial' if name == 'exr' else 'beh10real'
        for f in [f'audit/{name}.json', f'{name}/manifest.json', name+'.out',
                  name+'.targets.json', name+'.hashes.json', name+'.packed.json',
                  name+'.strict.code', name+'.time', name+'.db.sha']:
            pack.include(folder, folder / batch / f)
        for f in [name+'.out', 'audit/'+name+'.json', name+'.targets.json']:
            pack.include(folder, folder / old / f)
        for f in ('single', 'structure'):
            pack.include(folder, folder / 'review' / f'{batch}-{f}-{name}.json')
    logs(pack, work, 'r9real.log', 'r9real-single.code', 'r9audit.log', 'r9triage.log',
         'quota-wide9.log', 'wide9.log', 'single9.log')
    pack.save(out / 'projects.tar.xz')


def tests(work, out):
    pack = Pack()
    for offset in range(0, 303, 15):
        name = 'batch-%03d.json' % offset
        pack.add('regression/' + name, work / 'regression9' / name)
    logs(pack, work, 'types9.log', 'parser9.log', 'analyzer9.log', 'regression9.log',
         'matrix9.log', 'export9.log', 'quota-matrix9.log', 'quota-analyzer9.log',
         'quota-regression9.log', 'quota-regression9.code', 'quota-analyzer9.code')
    for target in ('types', 'parser', 'analyzer', 'regression'):
        name = target + '9.code'
        assert (work / name).read_text().strip() == '0'
        logs(pack, work, name)
    dep = catalog.root.parent / 'validation-20261220-behavior/replay'
    pack.dump('dependencies.json', {str(f.relative_to(catalog.root.parent)): digest(f)
              for f in sorted(dep.iterdir()) if f.is_file() and f.suffix in ('.py', '.cjs')})
    build = root / 'engine/native/clang-extractor/build'
    pack.dump('executables.json', {n: digest(f) for n, f in {
        'extractor': build / 'yasa-clang-extractor',
        'driver': build / 'yasa-clang-driver',
        'plugin': work.parent / 'plugin-v26/yasa-project-ast.so'}.items()})
    pack.save(out / 'regression.tar.xz')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable Python assertions')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('targets', nargs='+', choices=['projects', 'regression', 'final', 'dumps'])
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    work, out = args.work.resolve(), args.out.resolve()
    for target in args.targets:
        if (out / (target + '.tar.xz')).exists():
            raise SystemExit('Use a new output directory')
        if target == 'final':
            trials(work / 'matrix9', out, True)
        elif target == 'dumps':
            dump_bundle(work / 'matrix9', out)
        elif target == 'projects':
            projects(work, out)
        else:
            tests(work, out)
