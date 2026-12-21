"""Run and independently check specializations against the original runs."""
import argparse
from pathlib import Path

from protocol import (FINAL, MODES, ROOT, Pack, digest, freeze, obj, open_archive,
                      previous, record, run, sig, signature)
import fixed_inputs


def execute(work, engine, jobs):
    work.mkdir(parents=True, exist_ok=False)
    source = work/'fixed_inputs'
    code = sig(signature(engine))
    freeze(source, Path('/usr/include/glib-2.0'), Path('recastnavigation'), jobs, fixed_inputs)
    previous.native_programs(source, fixed_inputs)
    run(source, work/'results', engine, MODES, jobs, True, None)
    assert sig(signature(engine)) == code
    for mode in MODES:
        errors = {name: row['wrong'] for name, row in obj(work/'results'/(mode+'.json')).items()
                  if row['wrong']}
        if errors:
            raise ValueError(f'{mode} mismatches {errors}')


def package(work, output):
    folder = work/'fixed_inputs'
    plan = previous.native_programs(folder, fixed_inputs)
    data = Pack()
    assert sig(obj(work/'results/worker.json')['engine']) == FINAL
    for filename in ('plan.json', 'reference.json'):
        data.add(Path('inputs/fixed_inputs')/filename, folder/filename)
    for name, item in plan['cases'].items():
        key = Path(name)/('main.'+item['lang'])
        data.add(Path('inputs/fixed_inputs')/key, folder/key)
    record(data, Path('final/fixed_inputs'), work/'results', plan, 'fixed_inputs')
    if output.exists():
        raise FileExistsError(output)
    data.save(output)


def originals():
    from protocol import GROUPS
    from post import EXTRA
    records = {}
    for archive, modules in [('paired', GROUPS), ('combinations', {k: v[0] for k, v in EXTRA.items()})]:
        bank = open_archive(ROOT/'evidence'/f'{archive}.tar.xz')
        for group, module in modules.items():
            folder = bank/'inputs'/group
            plan = previous.native_programs(folder, module)
            trials = obj(folder/'reference.json')['trials']
            values = obj(bank/'final'/group/'auto.json')
            for name, item in plan['cases'].items():
                if len(item['runs']) > 1:
                    records[group, name] = (item, trials[name], values[name]['actual'])
        del bank, folder
    return records


def compare(bank, write=False):
    from collections import Counter, defaultdict
    import csv
    from io import StringIO
    import json
    from score import measured
    folder = bank/'inputs/fixed_inputs'
    plan = previous.native_programs(folder, fixed_inputs)
    raw = obj(folder/'reference.json')['trials']
    assert digest(folder/'plan.json') == '733b26818c7f2cf2c6f31e78d5ea94282b1fe10f16b917e8c5b25e32f6732e79'
    parents = originals()
    scored = measured(bank, 'fixed_inputs', plan, 'final')
    totals = defaultdict(Counter)
    sets = defaultdict(set)
    seen = set()
    out = StringIO(newline='')
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(['group', 'program', 'language', 'argc', 'line', 'reference', 'native', 'cli'])
    for group, name, count, spec in fixed_inputs.variants():
        key = f'{name}-arg{count}'
        item, trials, _ = parents[group, name]
        assert (group, name, count) not in seen
        seen.add((group, name, count))
        assert list(spec.runs[0]) == item['runs'][count-1]
        # Same three compilers/flags and the exact same output as the original
        # with argc=count, now compiled as a local initialized to that count.
        originals_for_input = [t for t in trials if len(t['args']) == count-1]
        assert len(originals_for_input) == 3
        assert raw[key] == [dict(trial, args=[]) for trial in originals_for_input]
        scores = [scored[mode, key][0] for mode in ('auto', 'off')]
        sites = plan['cases'][key]['expected']
        for label in (group, spec.lang, 'all'):
            totals[label].update(programs=int(count == 1), variants=1, readings=len(sites),
                                 compilerRuns=len(originals_for_input))
        for (line, target), (i, native), (j, cli) in zip(sites, *[s['actual'] for s in scores], strict=True):
            assert line == i == j and len(target) == 1
            sets[group, name, line].add(target[0])
            writer.writerow([group, name, spec.lang, count, line, target[0], json.dumps(native), json.dumps(cli)])
            for label in (group, spec.lang, 'all'):
                totals[label].update(nativeMatches=int(native == target), cliMatches=int(cli == target))
    assert seen == {(g, n, c) for (g, n), (case, _, _) in parents.items()
                    for c in range(1, len(case['runs'])+1)}
    for (group, name), (case, _, combined) in parents.items():
        # The dynamic reference for each fixed input must reconstruct the
        # archived union of the unchanged program at that line.
        assert case['expected'] == combined
        for label in (group, case['lang'], 'all'):
            totals[label].update(originalSites=len(combined),
                                 multiValuedSites=sum(len(values)>1 for _,values in combined))
        for line, values in combined:
            assert sorted(sets[group, name, line]) == values
    assert totals['all']['programs'] == 48 and len(seen) == 190 and totals['all']['readings'] == 704
    assert len(sets) == 156 and totals['all']['multiValuedSites'] == 142
    print('Fixed inputs:', dict(totals['all']), 'across', len(sets), 'original sites')
    paths = {'input-checks.csv': out.getvalue(),
             'input-groups.json': json.dumps(dict(totals), indent=2, sort_keys=True)+'\n'}
    for name, content in paths.items():
        if write:
            (ROOT/name).write_text(content)
        else:
            assert (ROOT/name).read_text() == content, name
    return totals


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with Python assertions enabled')
    parser = argparse.ArgumentParser(description=__doc__)
    task = parser.add_mutually_exclusive_group()
    task.add_argument('--run', type=Path, help='fresh run in a new directory')
    task.add_argument('--package', type=Path, help='package original measurement directory once')
    parser.add_argument('--engine', type=Path, default=Path('engine'))
    parser.add_argument('--jobs', type=int, default=2, choices=range(1, 5))
    parser.add_argument('--write', action='store_true', help='regenerate fixed input tables from the archive')
    args = parser.parse_args()
    if args.run:
        execute(args.run.resolve(), args.engine.resolve(), args.jobs)
    else:
        archive = ROOT/'evidence/fixed-inputs.tar.xz'
        if args.package:
            package(args.package.resolve(), archive)
        rows = compare(open_archive(archive), args.write)
        for key in ('nativeMatches', 'cliMatches'):
            if rows['all'][key] != rows['all']['readings']:
                raise ValueError(f'Fixed-input differences in {key}. Inspect input-checks.csv.')
