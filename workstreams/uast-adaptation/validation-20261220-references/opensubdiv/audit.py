"""Verify the two snapshots on identical header drivers, without running a binary."""
from pathlib import Path
import json
import os
import re
from experiment import (catalog, digest, drivers, headers, here, numeric, obj,
                        open_archive, reads, sha, sig)
from measure import check_manifest, command
from recheck import graph_check, tree_check, unique

data = here / 'evidence'


def inputs(old, project):
    folder = old / 'drivers'
    plan = obj(folder / 'plan.json')
    archive = obj(project / 'scope.json')['projects']['opensubdiv']['archive']
    assert plan['source'] == archive and plan['generator'] == digest(here / 'experiment.py')
    assert plan['reads'] == [list(t) for t in reads]
    assert list(plan['headers']) == headers
    assert plan['support'] == digest(folder / 'output.c') == sha(numeric.helper.encode())
    assert plan['cases'] == {n: r for n, _, r in drivers()}
    ref = obj(folder / 'reference.json')
    assert ref['plan'] == digest(folder / 'plan.json')
    assert list(ref['trials']) == list(plan['cases'])
    for name, code, item in drivers():
        assert digest(folder / name / 'main.cpp') == sha(code.encode()) == item['sha']
        trials = ref['trials'][name]
        assert len(trials) == 3
        for i, trial in enumerate(trials):
            assert trial['compiler'] == ('clang++' if i < 2 else 'g++')
            assert trial['flags'] == ['-std=c++17', '-O0' if not i else '-O2',
                                      '-pedantic-errors', '-Werror', '-Wall', '-Wextra']
            assert trial['output'] == ''.join(f'{n} {v}\n' for n, v in item['expected'])
    pilot = old / 'pilot'
    early = obj(pilot / 'drivers/plan.json')
    assert early['generator'] == digest(pilot / 'first.py')
    assert {**early, 'generator': plan['generator']} == plan
    first_ref = obj(pilot / 'drivers/reference.json')
    assert first_ref['plan'] == digest(pilot / 'drivers/plan.json')
    assert first_ref['trials'] == ref['trials']
    experiment = pilot / 'auto/float-direct'
    assert obj(experiment / 'report/analysis-manifest.json')['domains'][0]['entryPointCount'] == 51
    assert events(experiment, omit_path=True) == events(old / 'auto/float-direct/observed', omit_path=True)
    return plan


def events(folder, omit_path=False):
    result = [json.loads(line, object_pairs_hook=unique)
              for line in (folder / 'measure.jsonl').read_bytes().splitlines()]
    if omit_path:
        for e in result:
            del e['file']
    return result


def canonicalize(trees, report):
    # Share a bijection between the UAST and the call graph. Do not erase
    # identifiers, diagnostics, source columns, array indices or call targets.
    pointers, hashes = {}, {}
    prefix = str(report) + '/units/'

    def replace(node, key=''):
        if isinstance(node, list):
            return [replace(x) for x in node]
        if isinstance(node, dict):
            mapped = {k.replace(prefix, '<out>/units/'): replace(node[k], k) for k in sorted(node)}
            assert len(mapped) == len(node)
            return mapped
        if isinstance(node, str):
            if key in ('nodehash', 'nodeHash', 'callSiteNodehash') and re.fullmatch('[a-f0-9]{32}', node):
                return hashes.setdefault(node, len(hashes))
            if key in ('id', 'clangDeclarationId', 'declaration', 'typeAliasDeclId',
                       'clangAutomaticDestructor', 'inheritedFrom', 'specializationDeclId',
                       'selected', 'declared', 'declarationId') and re.fullmatch('0x[0-9a-f]+', node):
                return pointers.setdefault(node, len(pointers))
            return node.replace(prefix, '<out>/units/')
        return node

    return [replace(item) for item in trees]


def target_lines(report):
    g = report['domains'][0]['graph']
    calls = []
    for edge in g['edges'].values():
        caller = g['nodes'][edge['sourceNodeId']]['funcDef']
        if not isinstance(caller, dict) or caller['name'] != 'main':
            continue
        callee = g['nodes'][edge['targetNodeId']]['funcDef']
        if not isinstance(callee, dict):
            continue
        loc = callee['loc']
        calls.append((edge['callSite']['loc']['start']['line'], callee['name'],
                      Path(loc['sourcefile']).name, loc['start']['line']))
    return sorted(calls)


def location_sites(node, function=None, callee=None):
    if isinstance(node, list):
        for item in node:
            yield from location_sites(item, function, callee)
    if not isinstance(node, dict):
        return
    if node.get('type') == 'FunctionDefinition':
        function = node.get('name')
    if node.get('type') == 'CallExpression':
        callee = (node.get('callee') or {}).get('name')
    meta = node.get('_meta', {})
    if meta.get('clang', {}).get('kind') == 'SourceLocExpr':
        loc = meta['originalLocation']
        assert loc['start']['line'] == loc['end']['line']
        if node['type'] == 'Literal':
            if meta['clang']['type'] == 'const char *':
                assert os.path.normpath(node['value']) == loc['sourcefile']
            else:
                assert node['value'] == loc['start']['line']
        yield (function, callee, tuple(Path(loc['sourcefile']).parts[-3:]),
               loc['start']['line'], node['type'], meta['clang']['type'])
    for k, value in node.items():
        if k not in ('loc', '_meta'):
            yield from location_sites(value, function, callee)


def verify_report(stage, name, mode, directory, key, item):
    src, = obj(directory / 'compile_commands.json')
    path = Path(src['file'])
    assert path.parts[-3:] == ('drivers', name, 'main.cpp')
    assert src == dict(file=str(path), directory=str(path.parent),
                       arguments=['clang++', '-std=c++17', '-c', str(path)])
    assert obj(directory / 'rules.json') == [dict(checkerIds=['taint_flow_c_cpp_input'], sources={}, sinks={})]
    dest = directory / key
    request = obj(dest / 'request.json')
    report = dest / 'report'
    target = Path(request['command'][-1])
    assert target.parts[-4:] == (mode, name, key, 'report')
    assert request['command'] == command(path, target.parents[1], mode, target)
    md = obj(report / 'analysis-manifest.json')
    unit = check_manifest(directory, md, path, name, mode)
    assert request['returncode'] == (2 if md['status'] == 'partial' else 0)
    ast = obj(report / 'units' / unit['unitId'] / 'uast.json')
    gaps = ast['_meta']['clangBackend']['unsupported']
    tree_check(ast, str(path), gaps)
    # Both CLI-only nodes belong to one assert in a separate template.
    kind = 'Noop' if mode == 'off' else 'Literal'
    where = ('CombineVertexVertexMasks', '__assert_fail', ('opensubdiv', 'sdc', 'scheme.h'), 289, kind)
    expected = [(*where, t) for t in ('const char *', 'unsigned int')]
    assert sorted(location_sites(ast)) == expected, (stage, name, mode, key)
    assert md['status'] == ('partial' if gaps else 'complete')
    assert unit['diagnostics'] == [dict(code='clang_conversion_partial', message=f'{k}: {v}')
                                    for k, v in gaps.items()]
    assert md['started'] <= md['finished']
    for tag in ['started', 'finished']:
        del md[tag]
    for tag in ['nativeAttemptMs', 'fallbackMs', 'totalMs']:
        n = unit['frontend'].pop(tag, None)
        assert n is None or (type(n) in (int, float) and n >= 0)
    graph = obj(report / 'callgraph.json')
    graph_check(graph, name, str(path), [n for n, _ in item['expected']], True)
    sarif = obj(report / 'report.sarif')
    assert not sarif['runs'][0]['results']
    fingerprints = [sig(md), *map(sig, canonicalize([ast, graph, sarif], target))]
    return fingerprints, path, target_lines(graph), gaps, md['domains'][0]['entryPointCount']


def check_pair(pack, stage, name, mode, item):
    folder = pack / mode / name
    observed = verify_report(stage, name, mode, folder, 'observed', item)
    plain = verify_report(stage, name, mode, folder, 'control', item)
    assert observed == plain, (stage, name, mode, 'control mismatch',
        [i for i, (a, b) in enumerate(zip(observed[0], plain[0])) if a != b])
    _, path, calls, gaps, entries = observed
    trace = events(folder / 'observed')
    assert len(trace) == len(item['expected']) == 10
    for row in trace:
        first = row['first']
        assert first['value'] is None or (first['kind'] == 'Literal' and type(first['value']) is int)
    r = numeric.assess(item, trace, str(path))
    assert r['ordered'] and r == obj(folder / 'observed/result.json')
    actual = [v for n, v in r['actual']]
    expected = [v for n, v in item['expected']]
    assert actual[7:] == expected[7:]
    if stage == 'r9':
        assert actual == expected
        assert sum(k[1] == 'LocalMask' for k in calls) == 3
        if name.endswith('-template'):
            assert [(k[1], k[2], k[3]) for k in calls if k[1].startswith('assign')] == [
                ('assignCornerLimitMask', 'bilinearScheme.h', 83),
                ('assignCornerLimitTangentMasks', 'bilinearScheme.h', 117)]
    if name.endswith('-accessor'):
        assert sum(k[1] == 'VertexWeight' for k in calls) == 3
        assert sum(k[1] == 'EdgeWeight' for k in calls) == 4
    return dict(entry_points=entries, direct_targets=calls, conversion=gaps, actual=actual,
                kinds=[v['first']['kind'] for v in trace], unresolved=r['unresolved'],
                changed_ok=sum(x == y for x, y in zip(actual[:7], expected[:7])), unchanged_ok=3)


def evaluate():
    project = open_archive(catalog.evidence / 'projects.tar.xz')
    origin = obj(project / 'refs1/opensubdiv.targets.json')
    rows = [r for r in origin['targets'] if r['reason'] == 'dependent_assignment_target']
    grouping = {}
    for name in sorted(set(r['name'] for r in rows)):
        group = [r for r in rows if r['name'] == name]
        grouping[name] = dict(lines=len({(r['file'], r['line']) for r in group}),
                              units=len({r['entry'] for r in group}),
                              occurrences=sum(r['occurrences'] for r in group))
    assert sum(r['occurrences'] for r in grouping.values()) == 744
    assert len({(r['file'],r['line']) for r in rows}) == 183
    assert {91, 131, 132, 133, 135, 136, 137} <= {
        r['line'] for r in rows if r['file'].endswith('/sdc/bilinearScheme.h')}
    r8 = open_archive(data / 'r8.tar.xz')
    plan = inputs(r8, project)
    snapshots = {}
    for tag, pack in [('r8', r8), ('r9', open_archive(data / 'r9.tar.xz'))]:
        worker = obj(pack / 'worker.json')
        assert worker['observer'] == digest(numeric.here / 'observe.cjs')
        code = worker['engine']
        if tag == 'r8':
            older = code
            assert sig(code) == obj(catalog.evidence / 'summary.json')['source_versions']['r8']
        else:
            assert code == obj(data / 'engine.json')
            assert worker['observedWorker'] == obj(r8 / 'worker.json')['observedWorker']
            assert set(code) == set(older)
            assert {n for n in code if code[n] != older[n]} == {
                'src/engine/analyzer/c-family/c-family-analyzer.ts',
                'src/engine/analyzer/c-family/c/c-analyzer.ts',
                'src/engine/parser/c-family/clang-uast.ts'}
        cases = {}
        for name, item in plan['cases'].items():
            a, b = [check_pair(pack, tag, name, mode, item) for mode in catalog.modes]
            # Compare behavior and main-call bindings exactly. Keep both
            # diagnostic maps: this project has a real CLI-only difference.
            assert b['conversion'] == {**a['conversion'], 'SourceLocExpr': 2}
            assert 'SourceLocExpr' not in a['conversion']
            assert {**a, 'conversion': b['conversion']} == b, (name, tag, 'inconsistent readings')
            a['conversion'] = {'auto': a['conversion'], 'off': b['conversion']}
            cases[name] = a
            if tag == 'r9':
                for mode in catalog.modes:
                    for file in ('compile_commands.json', 'profile.json', 'rules.json'):
                        assert digest(pack / mode / name / file) == digest(r8 / mode / name / file)
                assert a['conversion'] == snapshots['r8']['cases'][name]['conversion']
        snapshots[tag] = dict(code=sig(code), cases=cases,
            written=sum(v['changed_ok'] for v in cases.values()),
            untouched=sum(v['unchanged_ok'] for v in cases.values()),
            unknown=sum(v['unresolved'] for v in cases.values()))
        print(tag, snapshots[tag]['written'], '/ 42 written,', snapshots[tag]['untouched'],
              '/ 18 untouched,', snapshots[tag]['unknown'], 'unknown', flush=True)
    return dict(project_sites=grouping, drivers=plan['cases'], expected=reads,
                snapshots=snapshots, paired_controls=24)


if __name__ == '__main__':
    evaluate()
