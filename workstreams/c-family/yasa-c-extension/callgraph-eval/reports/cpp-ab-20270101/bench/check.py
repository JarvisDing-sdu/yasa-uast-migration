#!/usr/bin/env python3
"""Compare archived formal runs, not against a ground-truth call graph."""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re

WORK = Path(__file__).resolve().parents[1]
OUT = WORK / 'bench' / 'parity.json'
TARGETS = {'abseil': 14, 'jsoncpp': 3}
NAMES = [f'{i:02}{side}' for i in range(1, 11) for side in 'AB']
ADDRESS = re.compile(rb'"(?:id|clangDeclarationId|declarationId|specializationDeclId)"[ \t\r\n]*:[ \t\r\n]*"(0x[0-9a-fA-F]+)"')
GRAPH_COUNTS = {}


def regular(path):
    if path.resolve() != path or not path.is_file():
        raise FileNotFoundError
    return path


def load(path):
    with regular(path).open(encoding='utf-8') as f:
        obj = json.load(f)
    if not isinstance(obj, dict):
        raise TypeError
    return obj


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(',', ':'),
                                     allow_nan=False).encode()).hexdigest()


def label(value):
    if isinstance(value, str) and re.fullmatch(r'[\w.:+@-]{1,180}', value):
        return value
    return 'sha256:' + digest(value)


def uast(path):
    data = regular(path).read_bytes()
    if not data.startswith((b'{', b'[')) or not data.rstrip().endswith((b'}', b']')):
        raise ValueError
    # In valid JSON a quote inside a string must be escaped. An opening
    # object-key quote cannot follow a backslash. Preserve all other bytes.
    ids = {}
    h = hashlib.sha256()
    view = memoryview(data)
    pos = 0
    for match in ADDRESS.finditer(data):
        if match.start() and data[match.start() - 1] == 92:
            continue
        key = match[1]
        if key not in ids:
            # NUL cannot occur literally in a JSON string, so a non-address
            # value cannot collide with the replacement for an address.
            ids[key] = b'\0' + len(ids).to_bytes(8, 'big') + b'\0'
        h.update(view[pos:match.start(1)])
        h.update(ids[key])
        pos = match.end(1)
    h.update(view[pos:])
    return h.hexdigest(), len(ids)


def number(x):
    return type(x) in (float, int) and math.isfinite(x) and x >= 0


def timings(obj):
    return isinstance(obj, dict) and bool(obj) and all(
        timings(v) if isinstance(v, dict) else number(v) for v in obj.values())


def metrics(m, dataset, name, run, errors):
    status, code = m.get('manifest_status'), m.get('exit')
    run['metrics_status'] = label(status)
    for k in ('exit', 'elapsed_s', 'samples', 'sample_errors'):
        v = m.get(k)
        run[k] = v if type(v) in (float, int) and math.isfinite(v) else None
    if (m.get('dataset'), m.get('pair'), m.get('side')) != (dataset, int(name[:2]), name[-1]):
        errors.append('metrics identity')
    if type(code) is not int or (code, status) not in ((2, 'partial'), (0, 'complete')):
        errors.append('exit/status')
    if (m.get('timed_out') is not False or m.get('failed') is not False or
            m.get('errors') != {} or m.get('partial') is not (status == 'partial')):
        errors.append('metrics flags/errors')
    if type(m.get('sample_errors')) is not int or m['sample_errors'] != 0:
        errors.append('sample_errors')
    if type(m.get('samples')) is not int or m['samples'] < 1:
        errors.append('samples')
    t = m.get('phase_timings')
    if not (number(run['elapsed_s']) and run['elapsed_s'] > 0 and timings(t)
            and all(number(t.get(k)) for k in ('preprocessMs', 'uastConversionMs',
                     'callgraphBuildMs', 'workerWallMs', 'totalMs')) and t['totalMs'] > 0):
        errors.append('invalid timing')
    else:
        run['totalMs'] = t['totalMs']


def graph(path, run, m, errors):
    raw = regular(path).read_bytes()
    sha = run['graph_sha256'] = hashlib.sha256(raw).hexdigest()
    if sha not in GRAPH_COUNTS:
        domains = json.loads(raw)['domains']
        if not isinstance(domains, list) or not domains:
            raise ValueError
        counts = []
        for d in domains:
            g = d['graph']
            if not all(isinstance(g[k], (dict, list)) for k in ('nodes', 'edges')):
                raise TypeError
            counts.append({'domainId': d['domainId'], 'nodes': len(g['nodes']), 'edges': len(g['edges'])})
        GRAPH_COUNTS[sha] = dict(domains=counts, nodes=sum(d['nodes'] for d in counts),
                                 edges=sum(d['edges'] for d in counts))
    counts = GRAPH_COUNTS[sha]
    run['graph'] = {k: counts[k] for k in ('nodes', 'edges')}
    if m.get('graph') != counts:
        errors.append('metrics graph counts')


def manifest(data, report, expected, run, errors, attempt):
    codes = Counter()
    run['diagnostic_codes'] = codes

    def diagnostics(obj, where):
        ds = obj.get('diagnostics')
        if not isinstance(ds, list):
            errors.append(where + ': missing/invalid diagnostics')
        else:
            for d in ds:
                code = d.get('code') if isinstance(d, dict) else None
                if not isinstance(code, str) or not code:
                    errors.append(where + ': invalid diagnostic code')
                codes[label(code)] += 1
        # Hash the full ordered list, not a set or a histogram.
        return digest(ds)

    run['status'] = label(data.get('status'))
    if run['status'] not in ('partial', 'complete') or run['status'] != run.get('metrics_status'):
        errors.append('manifest status')
    run['diagnostics_sha256'] = diagnostics(data, 'root')
    domains = data.get('domains')
    if not isinstance(domains, list) or not domains:
        errors.append('manifest domains')
        domains = []
    run['domains'] = []
    for i, d in enumerate(domains):
        if not isinstance(d, dict):
            errors.append(f'domain {i}: invalid')
            continue
        fields = {k: d.get(k) for k in ('domainId', 'status', 'entryPointCount')}
        n = fields['entryPointCount']
        if not all(isinstance(fields[k], str) and fields[k] for k in ('domainId', 'status')) or type(n) is not int or n < 0:
            errors.append(f'domain {i}: invalid fields')
        row = {'domainId': label(fields['domainId']), 'status': label(fields['status']),
               'entryPointCount': n if type(n) is int else None, 'sha256': digest(fields)}
        if 'diagnostics' in d:
            row['diagnostics_sha256'] = diagnostics(d, f'domain {i}')
        run['domains'].append(row)
    units = data.get('units')
    if not isinstance(units, list):
        errors.append('manifest units')
        units = []
    run['unit_count'] = len(units)
    if len(units) != expected:
        errors.append(f'expected {expected} units, found {len(units)}')
    run['unit_order'] = []
    for i, unit in enumerate(units):
        if not isinstance(unit, dict):
            errors.append(f'unit {i}: invalid')
            continue
        uid = unit.get('unitId')
        if not isinstance(uid, str) or not uid or uid in ('.', '..') or Path(uid).name != uid or '\0' in uid:
            errors.append(f'unit {i}: invalid unitId')
            continue
        key = label(uid)
        run['unit_order'].append(key)
        if key in run['units']:
            errors.append(f'{key}: duplicate unitId')
            continue
        row = run['units'][key] = {}
        fields = {k: unit.get(k) for k in ('unitId', 'sourceFile', 'language', 'status')}
        if not all(isinstance(v, str) and v for v in fields.values()):
            errors.append(f'{key}: missing/invalid unit fields')
        frontend = unit.get('frontend')
        fields['actual'] = frontend.get('actual') if isinstance(frontend, dict) else None
        if fields['actual'] != 'native':
            errors.append(f'{key}: frontend.actual != native')
        row.update(status=label(fields['status']), actual=label(fields['actual']),
                   fields_sha256=digest(fields), diagnostics_sha256=diagnostics(unit, key))
        folder = report / 'units' / uid
        result = attempt(key + '/uast.json', uast, folder / 'uast.json')
        if result:
            row['uast_sha256'], row['addresses'] = result
        def project():
            with regular(folder / 'project.txt').open('rb') as f:
                return hashlib.file_digest(f, 'sha256').hexdigest()
        row['project_sha256'] = attempt(key + '/project.txt', project)


def workers(root, run, errors, attempt):
    if root.resolve() != root:
        raise ValueError
    paths = sorted(root.rglob('worker-state.json'))
    rows = run['workers'] = {}
    if not paths or len(paths) != len(run.get('domains', [])):
        errors.append(f'worker-state count: {len(paths)} vs {len(run.get("domains", []))} domains')
    for path in paths:
        key = '/'.join(label(p) for p in path.relative_to(root).parts)
        obj = attempt(key, load, path)
        if obj is None:
            continue
        row = rows[key] = {}
        for field in ('exceptionCount', 'timedOutEntryPoints'):
            value = obj.get(field)
            if field == 'timedOutEntryPoints' and isinstance(value, list):
                value = len(value)
            row[field] = value if type(value) is int else None
            if row[field] != 0:
                errors.append(f'{key}: {field} missing, invalid or nonzero')


def inspect(dataset, name, expected):
    folder = WORK / 'raw' / dataset / name
    report = folder / 'report'
    errors = []
    run = {'errors': errors, 'units': {}}

    def attempt(what, fn, *args):
        try:
            return fn(*args)
        except Exception as exc:
            # Exception messages can contain absolute paths or report content.
            errors.append(f'{what}: {type(exc).__name__}')
            return None

    m = attempt('metrics.json', load, folder / 'metrics.json') or {}
    attempt('metrics validation', metrics, m, dataset, name, run, errors)
    attempt('callgraph.json', graph, report / 'callgraph.json', run, m, errors)
    data = attempt('analysis-manifest.json', load, report / 'analysis-manifest.json')
    if data is not None:
        attempt('manifest validation', manifest, data, report, expected, run, errors, attempt)
    attempt('worker-state.json', workers, report / 'domains', run, errors, attempt)
    print(dataset, name, run.get('status'), run.get('graph'),
          'diagnostics', dict(run.get('diagnostic_codes', {})), errors or 'checked', flush=True)
    return run


def compare(runs, left, right, expected):
    a, b = runs[left], runs[right]
    diffs = []
    for field in ('exit', 'status', 'graph_sha256', 'graph', 'diagnostics_sha256',
                  'domains', 'workers', 'unit_order', 'diagnostic_codes'):
        if a.get(field) is None or a.get(field) != b.get(field):
            diffs.append(field)
    totals = Counter()
    for key in sorted(a['units'].keys() | b['units'].keys()):
        u, v = a['units'].get(key, {}), b['units'].get(key, {})
        for field in ('fields_sha256', 'diagnostics_sha256', 'uast_sha256', 'project_sha256'):
            if u.get(field) is None or u.get(field) != v.get(field):
                diffs.append(f'{key}:{field}')
            else:
                totals[field] += 1
    invalid = [k for k in (left, right) if runs[k]['errors']]
    return {'left': left, 'right': right, 'invalid_runs': invalid, 'differences': diffs,
            'graph_equal': 'graph_sha256' not in diffs, 'expected_units': expected,
            'matched_units_by_field': dict(totals), 'ok': not invalid and not diffs}


def main():
    result = {'scope': 'Output parity only; partial is not complete. No ground-truth graph.',
              'datasets': {}, 'ok': True}
    for dataset, expected in TARGETS.items():
        runs = {k: inspect(dataset, k, expected) for k in NAMES}
        section = result['datasets'][dataset] = {'runs': runs, 'status_counts': dict(Counter(
            r.get('status', 'missing') for r in runs.values()))}
        for group, pairs in [('reference', [('01A', k) for k in NAMES[1:]]),
                             ('paired', list(zip(NAMES[::2], NAMES[1::2])))]:
            checks = [compare(runs, a, b, expected) for a, b in pairs]
            passed = sum(c['ok'] for c in checks)
            section[group] = {'checks': checks, 'passed': passed, 'total': len(checks),
                              'graph_matches': sum(c['graph_equal'] for c in checks),
                              'uast_matches': sum(c['matched_units_by_field'].get('uast_sha256', 0) for c in checks),
                              'expected_uasts': expected * len(checks)}
            print(dataset, group, f'{passed}/{len(checks)}', section['status_counts'])
            for c in checks:
                if not c['ok']:
                    result['ok'] = False
                    print(dataset, group, c['left'], c['right'], 'invalid', c['invalid_runs'],
                          'differences', c['differences'])
    print(result['scope'])
    if OUT.resolve() != OUT:
        raise ValueError('unsafe output path')
    OUT.write_text(json.dumps(result, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    return 0 if result['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
