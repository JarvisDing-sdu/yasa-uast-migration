"""Replay the EXACT drivers frozen by experiment.py, in a separate output directory."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from experiment import here, catalog, digest, sha, obj, sig, save, drivers, numeric, signature
from measure import paired


def run(before, out, engine):
    folder = before / 'drivers'
    plan = obj(folder / 'plan.json')
    assert digest(folder / 'plan.json') == obj(folder / 'reference.json')['plan']
    assert plan['generator'] == digest(here / 'experiment.py')
    assert plan['cases'] == {n: r for n, _, r in drivers()}
    assert digest(folder / 'output.c') == plan['support'] == sha(numeric.helper.encode())
    code = signature(engine)
    frozen = obj(here / 'evidence/engine.json')
    native = 'native/clang-extractor/build/yasa-clang-extractor'
    assert set(code) == set(frozen) and all(code[n] == h for n, h in frozen.items() if n != native)
    print('Engine', sig(code), 'same extractor binary:', frozen[native] == code[native], flush=True)
    out.mkdir()
    with TemporaryDirectory(dir=out) as tmp:
        copy = Path(tmp) / 'engine'
        patch = numeric.prepare(engine, copy)
        save(out / 'worker.json', patch)
        for mode in catalog.modes:
            dest = out / mode
            dest.mkdir()
            for name, item in plan['cases'].items():
                src = folder / name
                assert digest(src / 'main.cpp') == item['sha']
                for path, h in plan['headers'].items():
                    assert digest(src / 'opensubdiv' / path) == h
                paired(src / 'main.cpp', name, item, dest / name, mode, engine, copy)
        assert signature(copy) == {**code, str(numeric.worker): patch['observedWorker']}
        assert patch['observer'] == digest(copy / numeric.observer)
    assert signature(engine) == code
    for mode in catalog.modes:
        for name, item in plan['cases'].items():
            result = obj(out / mode / name / 'observed/result.json')
            assert result['ordered'] and result['actual'] == item['expected'], (mode, name)
    print('All readings matched. Partial conversion is evaluated separately.')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable Python assertions')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('before', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--engine', type=Path, default=Path('engine'))
    a = p.parse_args()
    run(a.before.resolve(), a.output.resolve(), a.engine.resolve())
