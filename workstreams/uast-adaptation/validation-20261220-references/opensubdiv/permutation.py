"""Four post-freeze controls. All backing cells begin with the same value."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from experiment import (read_headers, here, obj, save, signature, digest, sha, numeric,
                        catalog, room)
from measure import paired
from bundle import Pack, open_archive
from archive import include_report

positions = ['u[0]', 'v[0]', 'x[0]', 'x[1]', 'y[0]', 'y[1]', 'f[0]', 'f[1]', 'g[0]', 'g[1]']
# Hand-specified observation vectors. Do not derive the answer from the analyzer.
plans = {
    'forward': ('y', 'a,b', [-1,-1, 1,0, 0,1, 13,8,-6,13]),
    'reverse': ('y', 'b,a', [-1,-1, 0,1, 1,0, 13,8,-6,13]),
    'shared': ('x', 'a,b', [-1,-1, 0,1, 13,13, 13,8,-6,13]),
    'skip': ('y', '', [13,13, 13,13, 13,13, 13,8,-6,13]),
}
prefix = """#include "opensubdiv/sdc/bilinearScheme.h"
extern "C" void observe_integer(int,int);
struct Probe : OpenSubdiv::Sdc::Scheme<OpenSubdiv::Sdc::SCHEME_BILINEAR> {
    using Mask = LocalMask<int>;
    using Scheme::assignCornerLimitTangentMasks;
};
int main() {
    int u[1]={13}, v[1]={13};
    int x[2]={13,13}, y[2]={13,13}, f[2]={13,13}, g[2]={13,13};
    Probe method;
    (void)method;
    Probe::Mask a(u,x,f), b(v,@EDGE@,g);
"""
suffix = """    a.SetNumFaceWeights(2);
    b.SetNumFaceWeights(2);
    a.FaceWeight(1) = 8;
    b.FaceWeight(0) = -6;
"""


def drivers():
    for name, (array, order, expected) in plans.items():
        src = prefix.replace('@EDGE@', array)
        if order:
            src += '    method.assignCornerLimitTangentMasks(0,' + order + ');\n'
        src += suffix
        rows = []
        for expr, value in zip(positions, expected, strict=True):
            rows.append([src.count('\n')+1, value])
            src += '    observe_integer(' + expr + ',__LINE__);\n'
        src += '    return 0;\n}\n'
        yield name, src, dict(lang='cpp', expected=rows, sha=sha(src.encode()))


def freeze(folder, archive):
    room(folder.parent)
    source, raw = read_headers(archive)
    folder.mkdir(parents=True)
    records = {}
    (folder / 'output.c').write_text(numeric.helper)
    for name, src, item in drivers():
        dest = folder / name
        (dest / 'opensubdiv/sdc').mkdir(parents=True)
        (dest / 'main.cpp').write_text(src)
        for path, blob in raw.items():
            (dest / 'opensubdiv' / path).write_bytes(blob)
        records[name] = item
    plan = folder / 'plan.json'
    save(plan, dict(source=source, headers={k: sha(v) for k, v in raw.items()},
         generator=digest(Path(__file__)), support=digest(folder / 'output.c'),
         cases=records, positions=positions))
    print('Plan before builds', digest(plan), flush=True)
    trials = dict(numeric.ground(folder, n, item) for n, item in records.items())
    save(folder/'reference.json', dict(plan=digest(plan), trials=trials))
    print('Compiled and checked', sum(map(len, trials.values())), 'runs.', flush=True)


def measure_all(work, engine):
    folder = work/'drivers'
    plan = obj(folder/'plan.json')
    assert plan['generator'] == digest(Path(__file__))
    assert plan['cases'] == {n: item for n, _, item in drivers()}
    assert digest(folder/'plan.json') == obj(folder/'reference.json')['plan']
    code = signature(engine)
    frozen = obj(here/'evidence/engine.json')
    native = 'native/clang-extractor/build/yasa-clang-extractor'
    assert code.keys() == frozen.keys() and all(code[n] == frozen[n] for n in code if n != native)
    print('Extractor matches recorded build:', code[native] == frozen[native], flush=True)
    with TemporaryDirectory(dir=work) as temp:
        copy = Path(temp)/'engine'
        patch = numeric.prepare(engine, copy)
        save(work/'worker.json', patch)
        for mode in catalog.modes:
            dest = work/mode
            dest.mkdir()
            for name, item in plan['cases'].items():
                src = folder/name
                assert digest(src/'main.cpp') == item['sha']
                for path, h in plan['headers'].items():
                    assert digest(src/'opensubdiv'/path) == h
                paired(src/'main.cpp', name, item, dest/name, mode, engine, copy)
        assert signature(copy) == {**code, str(numeric.worker): patch['observedWorker']}
        assert patch['observer'] == digest(copy / numeric.observer)
    assert signature(engine) == code


def archive_run(work, destination):
    if destination.exists():
        raise FileExistsError(destination)
    pack = Pack()
    for path in ['worker.json','drivers/plan.json','drivers/reference.json','drivers/output.c']:
        pack.include(work, work/path)
    for name in plans:
        pack.include(work, work/'drivers'/name/'main.cpp')
        for mode in catalog.modes:
            case = work/mode/name
            for f in ('compile_commands.json', 'profile.json', 'rules.json',
                      'observed/measure.jsonl', 'observed/result.json'):
                pack.include(work, case/f)
            for k in ('observed','control'):
                pack.include(work, case/k/'request.json')
                include_report(pack, work, case/k/'report')
    pack.save(destination)
    files = open_archive(destination)
    assert all((files/f).read_bytes() == src.read_bytes() for f, src in pack.assets.items())


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable Python assertions')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path)
    parser.add_argument('--archive', type=Path)
    parser.add_argument('--engine', type=Path)
    parser.add_argument('--pack', type=Path)
    args = parser.parse_args()
    if not any((args.archive, args.engine, args.pack)):
        parser.error('Choose --archive to freeze, --engine to run, and/or --pack to collect')
    work = args.work.resolve()
    if args.archive:
        work.mkdir(exist_ok=True)
        freeze(work/'drivers', args.archive)
    if args.engine:
        measure_all(work, args.engine.resolve())
    if args.pack:
        archive_run(work, args.pack)
