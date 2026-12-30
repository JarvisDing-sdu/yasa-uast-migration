"""Read seven weights and three untouched array elements at three call depths."""
from pathlib import Path
import argparse
import sys
import tarfile
from tempfile import TemporaryDirectory

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / 'replay'))
import catalog
from bundle import open_archive
from compare import signature
from reference import save, digest, sha, room
from recheck import obj, sig
import numeric

headers = ['version.h', 'sdc/types.h', 'sdc/options.h', 'sdc/crease.h',
           'sdc/scheme.h', 'sdc/bilinearScheme.h']
reads = [('p[0]', 1), ('u[0]', -1), ('v[0]', -1),
         ('e1[0]', 1), ('e1[1]', 0), ('e2[0]', 0), ('e2[1]', 1),
         ('e0[0]', 31), ('e0[1]', 32), ('f[0]', 33)]
template = """#include "opensubdiv/sdc/bilinearScheme.h"
extern "C" void observe_integer(int,int);
using Value = @TYPE@;
struct Probe : OpenSubdiv::Sdc::Scheme<OpenSubdiv::Sdc::SCHEME_BILINEAR> {
    using Mask = LocalMask<Value>;
    using Scheme::assignCornerLimitMask;
    using Scheme::assignCornerLimitTangentMasks;
};
int main() {
    Value p[1]={11}, u[1]={12}, v[1]={13};
    Value e1[2]={21,22}, e2[2]={23,24};
    Value e0[2]={31,32}, f[1]={33};
    Probe method;
    Probe::Mask pos(p,e0,f), t1(u,e1,f), t2(v,e2,f);
    (void)method; (void)pos; (void)t1; (void)t2;
"""
body = {
    'direct': """    p[0]=1.0f;
    u[0]=-1.0f;
    e1[0]=1.0f;
    e1[1]=0.0f;
    v[0]=-1.0f;
    e2[0]=0.0f;
    e2[1]=1.0f;
""",
    'accessor': """    pos.VertexWeight(0)=1.0f;
    t1.VertexWeight(0)=-1.0f;
    t1.EdgeWeight(0)=1.0f;
    t1.EdgeWeight(1)=0.0f;
    t2.VertexWeight(0)=-1.0f;
    t2.EdgeWeight(0)=0.0f;
    t2.EdgeWeight(1)=1.0f;
""",
    'template': """    method.assignCornerLimitMask(0,pos);
    method.assignCornerLimitTangentMasks(0,t1,t2);
""",
}


def drivers():
    for value in ('float', 'int'):
        for depth, action in body.items():
            src = template.replace('@TYPE@', value) + action
            expected = []
            for expr, n in reads:
                expected.append([src.count('\n') + 1, n])
                src += '    observe_integer(' + expr + ',__LINE__);\n'
            src += '    return 0;\n}\n'
            yield value + '-' + depth, src, dict(lang='cpp', expected=expected, sha=sha(src.encode()))


def read_headers(archive):
    # Read the six allowlisted files from the exact project input already
    # recorded for the 47-unit target. No downloads and no extraction by path.
    digest_in_scope = obj(open_archive(catalog.evidence / 'projects.tar.xz') /
                          'scope.json')['projects']['opensubdiv']['archive']
    assert digest(archive) == digest_in_scope
    raw = {}
    with tarfile.open(archive, 'r:gz') as src:
        for name in headers:
            member = src.getmember('OpenSubdiv-3_6_0/opensubdiv/' + name)
            assert member.isfile() and 0 < member.size < 256 * 1024
            raw[name] = src.extractfile(member).read()
    return digest_in_scope, raw


def freeze(folder, archive):
    room(folder.parent)
    digest_in_scope, raw = read_headers(archive)
    folder.mkdir()
    records = {}
    (folder / 'output.c').write_text(numeric.helper)
    for name, code, item in drivers():
        dest = folder / name
        (dest / 'opensubdiv/sdc').mkdir(parents=True)
        (dest / 'main.cpp').write_text(code)
        for path, data in raw.items():
            (dest / 'opensubdiv' / path).write_bytes(data)
        records[name] = item
    save(folder / 'plan.json', dict(source=digest_in_scope, generator=digest(Path(__file__)),
         headers={p: sha(v) for p, v in raw.items()}, cases=records, reads=reads,
         support=digest(folder / 'output.c')))
    print('Frozen before worker run:', digest(folder / 'plan.json'), flush=True)
    trials = dict(numeric.ground(folder, name, item) for name, item in records.items())
    save(folder / 'reference.json', dict(plan=digest(folder / 'plan.json'), trials=trials))
    print(len(trials), 'drivers, all compiled readings agree', flush=True)


def run(root, engine):
    from measure import paired
    folder = root / 'drivers'
    plan = obj(folder / 'plan.json')
    assert digest(folder / 'plan.json') == obj(folder / 'reference.json')['plan']
    assert plan['generator'] == digest(Path(__file__))
    assert plan['cases'] == {n: r for n, _, r in drivers()}
    code = signature(engine)
    assert sig(code) == obj(catalog.evidence / 'summary.json')['source_versions']['r8']
    with TemporaryDirectory(dir=root) as tmp:
        copy = Path(tmp) / 'engine'
        patch = numeric.prepare(engine, copy)
        save(root / 'worker.json', patch)
        for mode in catalog.modes:
            dest = root / mode
            dest.mkdir()
            for name, item in plan['cases'].items():
                for path, h in plan['headers'].items():
                    assert digest(folder / name / 'opensubdiv' / path) == h
                paired(folder / name / 'main.cpp', name, item, dest / name, mode, engine, copy)
        assert signature(copy) == {**code, str(numeric.worker): patch['observedWorker']}
        assert patch['observer'] == digest(copy / numeric.observer)
    assert signature(engine) == code


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable Python assertions')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('--archive', type=Path)
    p.add_argument('--engine', type=Path)
    args = p.parse_args()
    work = args.work.resolve()
    if not (args.archive or args.engine):
        p.error('Supply --archive for native runs, --engine for analysis, or both')
    if args.archive:
        work.mkdir(exist_ok=True)
        freeze(work / 'drivers', args.archive.resolve())
    if args.engine:
        run(work, args.engine.resolve())
