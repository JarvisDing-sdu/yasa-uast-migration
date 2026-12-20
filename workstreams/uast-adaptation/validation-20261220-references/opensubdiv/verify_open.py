"""Recompute the OpenSubdiv comparison and R9 regressions from archived data."""
import argparse
import csv
import io
import json
import re
import sys

import audit as header
from experiment import catalog, digest, here, obj, open_archive, sig
from audit_support import dump_trials, project_trials, regression_trials
from audit_trials import stage_data
from test_controls import run as controls
import permutation as swap
from header_view import render

data = header.data
immutable = {'changes.patch', 'engine.json', 'r8.tar.xz', 'r9.tar.xz',
             'final.tar.xz', 'dumps.tar.xz', 'projects.tar.xz', 'regression.tar.xz',
             'permutation.tar.xz'}
views = {'summary.json', 'readings.csv', 'sources.json'}


def permutation_checks():
    pack = open_archive(data / 'permutation.tar.xz')
    original = open_archive(data / 'r8.tar.xz')
    assert digest(pack / 'worker.json') == digest(open_archive(data / 'r9.tar.xz') / 'worker.json')
    plan = obj(pack / 'drivers/plan.json')
    ref = obj(pack / 'drivers/reference.json')
    assert ref['plan'] == digest(pack / 'drivers/plan.json')
    assert plan['generator'] == digest(here / 'permutation.py')
    assert plan['positions'] == swap.positions
    frozen = obj(original / 'drivers/plan.json')
    for key in ('headers', 'source', 'support'):
        assert plan[key] == frozen[key]
    assert digest(pack / 'drivers/output.c') == plan['support']
    assert list(plan['cases']) == list(ref['trials']) == list(swap.plans)
    summary = {}
    for name, src, item in swap.drivers():
        assert (pack / 'drivers' / name / 'main.cpp').read_text() == src
        assert item == plan['cases'][name]
        runs = ref['trials'][name]
        assert len(runs) == 3
        for i, run in enumerate(runs):
            assert run['compiler'] == ('clang++' if i < 2 else 'g++')
            assert run['flags'] == ['-std=c++17', '-O0' if i == 0 else '-O2',
                                    '-pedantic-errors', '-Werror', '-Wall', '-Wextra']
            assert run['output'] == ''.join(f'{n} {v}\n' for n, v in item['expected'])
        results = {}
        for mode in catalog.modes:
            directory = pack / mode / name
            observed, control = [header.verify_report('r9', name, mode, directory, key, item)
                                 for key in ('observed', 'control')]
            assert observed == control
            _, path, targets, gaps, entries = observed
            trace = header.events(directory / 'observed')
            assert len(trace) == len(item['expected']) == 10
            assert all(e['first']['kind'] == 'Literal' and type(e['first']['value']) is int for e in trace)
            result = header.numeric.assess(item, trace, str(path))
            assert result == obj(directory / 'observed/result.json')
            assert result['ordered'] and not result['wrong'] and result['actual'] == item['expected']
            short = [(method, file, line) for _,method,file,line in targets]
            wanted = [('LocalMask', 'scheme.h', 215)]*2
            if name != 'skip':
                wanted.append(('assignCornerLimitTangentMasks', 'bilinearScheme.h', 117))
            wanted += [('SetNumFaceWeights', 'scheme.h', 229)]*2 + [('FaceWeight', 'scheme.h', 237)]*2
            assert short == wanted, (mode, name, short)
            results[mode] = dict(values=[v for _, v in result['actual']], calls=targets,
                                 gaps=gaps, entry_points=entries)
        a,b = (results[m] for m in catalog.modes)
        assert {**a, 'gaps': {**a['gaps'], 'SourceLocExpr': 2}} == b
        summary[name] = {**a, 'gaps': {k:v['gaps'] for k,v in results.items()}}
    changed = sum(n != 13 for row in summary.values() for n in row['values'])
    assert changed == 24
    print('Permutation controls: 24 changed and 16 unaffected, 8 worker pairs', flush=True)
    return dict(positions=swap.positions, cases=summary, written=changed, untouched=40-changed)


def workers(code):
    old = open_archive(catalog.evidence / 'final.tar.xz')
    post = open_archive(data / 'final.tar.xz')
    plans, rows, codes, pairs = stage_data(old, post, followup=True)
    assert codes == {'r9': code}
    for group in plans:
        for name in ('plan.json', 'reference.json'):
            assert digest(post / group / name) == digest(old / group / name)
    for run in rows:
        assert digest(old / run / 'results.json') == digest(post / run / 'results.json')
    assert pairs == 274
    tools = obj(post / 'final-control/toolchain.json')
    assert tools == obj(old / 'final-control/toolchain.json')
    negatives = controls(post)
    assert negatives == 30
    trees = dump_trials(open_archive(data / 'dumps.tar.xz'), post, plans, code)
    assert trees == obj(catalog.evidence / 'summary.json')['dumps']
    sites = {}
    for label, keys in [('single_input', set(plans) - set(catalog.multi)),
                        ('two_inputs', set(catalog.multi))]:
        sites[label] = dict(programs=sum(len(plans[g]) for g in keys),
                            exact=sum(len(i['expected']) for g in keys for i in plans[g].values()))
    print('R9', sites, pairs, 'observed/unmodified pairs, dump comparisons', trees, flush=True)
    return dict(matched=sites, controls=pairs, negative_controls=negatives, trees=trees, toolchain=tools)


def project_checks(code):
    baseline = open_archive(catalog.evidence / 'projects.tar.xz')
    new = open_archive(data / 'projects.tar.xz')
    assert digest(baseline / 'scope.json') == digest(new / 'scope.json')
    for name in catalog.projects:
        key = 'refs9wide' if name == 'exr' else 'refs9'
        prior = catalog.project_folder(name)
        assert obj(baseline / prior / (name+'.targets.json'))['targets'] == obj(new / key / (name+'.targets.json'))['targets']
        old = 'beh10serial' if name == 'exr' else 'beh10real'
        for f in [name+'.out', 'audit/'+name+'.json', name+'.targets.json']:
            assert digest(baseline / old / f) == digest(new / old / f)
    result = project_trials(new, {'r9': code}, stage='r9')
    earlier = obj(catalog.evidence / 'summary.json')['real']
    assert result['projects'] == earlier['projects'] and result['totals'] == earlier['totals']
    assert int((new / 'logs/r9real-single.code').read_text()) == 1
    assert result['totals']['reviewed'] == 15
    print('R9 project checks', result['totals'], flush=True)
    return result


def suite_checks(code, tools):
    pack = open_archive(data / 'regression.tar.xz')
    checks = regression_trials(pack, code, edition='9')
    assert checks['tests'] == {'parser9': 434, 'analyzer9': 277}
    for offset in range(0, 303, 15):
        witness = obj(pack / 'regression' / ('batch-%03d.json' % offset))
        assert witness['tools'] == {k: v for k, v in tools.items() if k != 'python3'}
    assert '303 programs in two modes' in (pack / 'logs/regression9.log').read_text()
    for name in ('analyzer9', 'regression9'):
        assert int((pack / 'logs' / ('quota-'+name+'.code')).read_text()) != 0
    assert 'AssertionError' in (pack / 'logs/quota-matrix9.log').read_text()
    print('R9 legacy and unit tests', checks, flush=True)
    return checks


def table(comparison):
    stream = io.StringIO()
    out = csv.writer(stream, lineterminator='\n')
    out.writerow(['case', 'position', 'group', 'source_line', 'reference',
                  'r8_value', 'r8_kind', 'r9_value', 'r9_kind'])
    for name, case in comparison['drivers'].items():
        old, new = [comparison['snapshots'][v]['cases'][name] for v in ('r8', 'r9')]
        for i, ((position, value), (line, expected)) in enumerate(
                zip(comparison['expected'], case['expected'], strict=True)):
            assert expected == value
            out.writerow([name, position, 'written' if i < 7 else 'unchanged', line, expected,
                          json.dumps(old['actual'][i]), old['kinds'][i], new['actual'][i], new['kinds'][i]])
    return stream.getvalue().encode()


def pretty(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()


def verify(write):
    sums = data / 'SHA256SUMS'
    lines = sums.read_text().splitlines()
    expected = {s.split()[1]: s.split()[0] for s in lines}
    assert len(lines) == len(expected)
    assert set(expected) == immutable | views or (write and set(expected) == immutable)
    assert immutable <= {p.name for p in data.iterdir() if p != sums} <= immutable | views
    for name, h in expected.items():
        if name in immutable or not write:
            assert digest(data / name) == h, name
    code = obj(data / 'engine.json')
    comparison = header.evaluate()
    assert comparison['snapshots']['r9']['code'] == sig(code)
    original = open_archive(catalog.evidence / 'development.tar.xz')
    base = obj(original / 'pre/run.json')['engine']
    changed = {p for p, h in code.items() if h != base.get(p)}
    edits = re.findall(r'^\+\+\+ b/(\S+)$', (data / 'changes.patch').read_text(), re.M)
    assert len(edits) == len(set(edits)) == 8
    assert set(edits) == changed | {'test/c-family/parser/test-clang-uast.ts',
                                    'test/c-family/analyzer/test-c-expression-semantics.ts'}
    fixed = workers(code)
    summary = dict(engine_baseline=catalog.base_engine, integration=catalog.integration,
                   patch=digest(data / 'changes.patch'), headers=comparison, matrix=fixed,
                   permutations=permutation_checks(),
                   projects=project_checks(code), regression=suite_checks(code, fixed['toolchain']))
    exhibit = here / 'readings.html'
    content = render(summary)
    if write:
        exhibit.write_bytes(content)
    else:
        assert exhibit.read_bytes() == content, 'readings.html'
    support = [*sorted(here.glob('*.py')), here/'readings.template.html', exhibit,
               catalog.evidence/'SHA256SUMS', catalog.evidence/'sources.json']
    files = {str(f.relative_to(catalog.root)): digest(f) for f in support}
    for src, h in obj(catalog.evidence/'sources.json').items():
        assert digest(catalog.root.parent / src) == h, src
    for file, blob in [('summary.json', pretty(summary)), ('readings.csv', table(comparison)),
                       ('sources.json', pretty(files))]:
        target = data / file
        if write:
            target.write_bytes(blob)
        else:
            assert target.read_bytes() == blob, file
    if write:
        sums.write_text(''.join(f'{digest(data / k)}  {k}\n' for k in sorted(immutable | views)))
    print('OpenSubdiv and all regression checks verified.')


if __name__ == '__main__':
    if not __debug__ or sys.version_info < (3, 12):
        raise SystemExit('Use Python 3.12+ with assertions enabled')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true', help='refresh only derived files')
    verify(parser.parse_args().write)
