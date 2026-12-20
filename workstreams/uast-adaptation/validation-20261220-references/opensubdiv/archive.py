"""Pack attributable observations only, without external project archives or build artifacts."""
import argparse
from pathlib import Path
from experiment import catalog, drivers, obj, here, digest
from bundle import Pack, open_archive


def include_report(pack, folder, dest):
    for filename in ('analysis-manifest.json', 'callgraph.json', 'report.sarif'):
        pack.include(folder, dest / filename)
    unit, = obj(dest / 'analysis-manifest.json')['units']
    pack.include(folder, dest / 'units' / unit['unitId'] / 'uast.json')


def bundle(root, stage, dest, pilot=None):
    pack = Pack()
    pack.include(root, root / 'worker.json')
    if stage == 'r8':
        for item in ['plan.json', 'reference.json', 'output.c']:
            pack.include(root, root / 'drivers' / item)
        for name, _, _ in drivers():
            pack.include(root, root / 'drivers' / name / 'main.cpp')
        if pilot:
            # The single-main check in the original micro-test harness
            # rejected this first attempt. It never enters the paired score.
            for name in ['first.py', 'drivers/plan.json', 'drivers/reference.json',
                         'auto/float-direct/report/analysis-manifest.json',
                         'auto/float-direct/measure.jsonl']:
                pack.add('pilot/' + name, pilot / name)
    for mode in catalog.modes:
        for name, _, _ in drivers():
            case = root / mode / name
            for f in ('compile_commands.json', 'profile.json', 'rules.json',
                      'observed/measure.jsonl', 'observed/result.json'):
                pack.include(root, case / f)
            for key in ('observed', 'control'):
                pack.include(root, case / key / 'request.json')
                include_report(pack, root, case / key / 'report')
    dest.mkdir(exist_ok=True, parents=True)
    target = dest / (stage + '.tar.xz')
    if target.exists():
        raise FileExistsError(target)
    pack.save(target)
    archive = open_archive(target)
    assert all((archive / name).read_bytes() == file.read_bytes() for name, file in pack.assets.items())
    print('Checked', len(pack.assets), 'files', digest(target))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    p.add_argument('stage', choices=('r8', 'r9'))
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--pilot', type=Path)
    args = p.parse_args()
    bundle(args.source, args.stage, args.out, args.pilot)
