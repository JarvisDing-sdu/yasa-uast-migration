"""Rerun the preceding seven groups and keep small, verifiable observations."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from protocol import (MODES, assess, check_invocation, digest, numeric, obj, previous,
                      run, save, sig, signature)


def selected(group, plan):
    # Two original guards had only two input values. Use their expanded
    # 6-input versions in thresholds exactly once, as in the previous report.
    return [n for n in plan['cases'] if group != 'guards' or n not in previous.REPLACED]


def recheck(inputs, output, engine, jobs):
    code = sig(signature(engine))
    output.mkdir(parents=True, exist_ok=True)
    for group, generator in previous.GROUPS.items():
        src = inputs / group
        plan = previous.native_programs(src, generator)
        names = selected(group, plan)
        target = output / (group + '.json')
        expected = dict(plan=digest(src/'plan.json'), reference=digest(src/'reference.json'), engine=code)
        if target.exists():
            saved = obj(target)
            assert saved['inputs'] == expected
        else:
            saved = dict(inputs=expected, auto={}, off={})
            with TemporaryDirectory(dir=output) as tmp:
                dest = Path(tmp) / 'test'
                run(src, dest, engine, MODES, jobs, False, names)
                for mode in MODES:
                    scores = obj(dest/(mode+'.json'))
                    for name in names:
                        item = plan['cases'][name]
                        case = dest/mode/name
                        stamp, source, gaps, _ = check_invocation(case,'observed',name,item,mode,item['options'])
                        trace = numeric.decode(case/'observed/measure.jsonl')
                        assert scores[name] == assess(item, trace, source)
                        saved[mode][name] = dict(trace=trace, signatures=stamp, gaps=gaps,
                                                 file=source, result=scores[name])
            save(target, saved)
        for mode in MODES:
            assert set(saved[mode]) == set(names)
            errors = sum(len(v['result']['wrong']) for v in saved[mode].values())
            print('previous',group,mode,len(names),'differences',errors,flush=True)
    assert code == sig(signature(engine))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('inputs', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--engine', type=Path, default=Path('engine'))
    p.add_argument('--jobs', type=int, default=2, choices=range(1, 5))
    a = p.parse_args()
    recheck(a.inputs.resolve(), a.output.resolve(), a.engine.resolve(), a.jobs)
