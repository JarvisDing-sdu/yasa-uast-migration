"""Replay the nine earlier value suites, keeping only checked receipts and traces."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from freeze import digest, numeric, obj, save, sig, signature
from readback import flags, run
from receipts import check_invocation, round13, verify_inputs


def replay(bank, dest, engine, jobs):
    code = sig(signature(engine))
    dest.mkdir(exist_ok=True)
    total = 0
    for group, (generator, _, _) in round13.items():
        src = bank / group
        plan = verify_inputs(src, generator)
        proof = dest / (group + '.json')
        stamp = dict(engine=code, plan=digest(src/'plan.json'), reference=digest(src/'reference.json'))
        if proof.exists():
            saved = obj(proof)
            assert saved['inputs'] == stamp
            assert all(sorted(saved[m]) == sorted(plan['cases']) for m in ('auto', 'off'))
        else:
            # Honor TMPDIR: two uncompressed OpenCV trees at once can fill
            # a per-user tmpfs quota even when df shows spare capacity.
            with TemporaryDirectory() as tmp:
                folder = Path(tmp) / 'run'
                run(src, folder, engine, 1 if group == 'vision' else jobs,
                    ['auto', 'off'], False, compact='minimal')
                saved = dict(inputs=stamp, auto={}, off={})
                for mode in ('auto', 'off'):
                    scores = obj(folder/(mode+'.json'))
                    for name, item in plan['cases'].items():
                        case = folder/mode/name
                        check, file, gaps, _ = check_invocation(
                            case, 'observed', name, item, mode, flags(item, Path(plan['projectRoot'])))
                        trace = numeric.decode(case/'observed/measure.jsonl')
                        assert scores[name] == numeric.assess(item, trace, file)
                        saved[mode][name] = dict(trace=trace, expected=item['expected'], gaps=gaps,
                                                  signatures=check, file=file, result=scores[name])
                save(proof, saved)
        for mode in ('auto','off'):
            wrong = sum(len(row['result']['wrong']) for row in saved[mode].values())
            print('previous', group, mode, len(saved[mode]), 'differences', wrong, flush=True)
        total += len(plan['cases'])
    assert total == 152 and sig(signature(engine)) == code


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bank', type=Path)
    parser.add_argument('dest', type=Path)
    parser.add_argument('--engine', type=Path, default=Path('engine'))
    parser.add_argument('--jobs', type=int, default=2, choices=range(1, 5))
    args = parser.parse_args()
    replay(args.bank.resolve(), args.dest.resolve(), args.engine.resolve(), args.jobs)
