"""Compare individual and batch exports. Validate references using compiler IDs in each unit."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import shlex
from tempfile import TemporaryDirectory

from protocol import PREVIOUS, digest, obj, open_archive, room, save, sig, signature
from project import check_calls, command, identifiers, nodes, normalize, payload, sha


def timer_sites(project, files):
    pattern = re.compile(r'^\s*rcScopedTimer\s+(\w+)\s*\(')
    sites = {}
    for f in files:
        lines = (project/f).read_text().splitlines()
        values = [[i, match[1]] for i, line in enumerate(lines, 1) if (match := pattern.match(line))]
        if values:
            sites[f] = values
    assert sum(map(len, sites.values())) == 30
    return sites


def timers(tree, source, expected):
    declarations, bodies, calls = {}, {}, {}
    for node in nodes(tree):
        meta = node.get('_meta') or {}
        clang = meta.get('clang', {})
        if node.get('type') == 'VariableDeclaration' and clang.get('type') == 'rcScopedTimer':
            origin = meta['originalLocation']
            assert origin['sourcefile'] == source and clang['id'] not in declarations
            declarations[clang['id']] = [origin['start']['line'], node['id']['name']]
        if node.get('type') == 'FunctionDefinition' and (node.get('id') or {}).get('name') == '~rcScopedTimer':
            assert meta['originalLocation']['sourcefile'].endswith('/Recast/Include/Recast.h')
            assert clang['kind'] == 'CXXDestructorDecl'
            bodies[clang['id']] = clang['mangledName']
        if node.get('type') == 'CallExpression' and meta.get('clangAutomaticDestructor'):
            callee = node['callee']
            if callee['_meta'].get('clangDestructorOwner') != 'rcScopedTimer':
                continue
            var = meta['clangAutomaticDestructor']
            assert var not in calls and callee['object']['_meta']['clangDeclarationId'] == var
            assert callee['property']['name'] == '~rcScopedTimer' and not node['arguments']
            assert meta['originalLocation']['sourcefile'] == source
            calls[var] = (callee['object']['name'], callee['property']['_meta']['clangDeclarationId'],
                          callee['_meta']['clangDestructorSymbol'], meta['originalLocation']['start']['line'])
    assert sorted(declarations.values()) == expected, (source, declarations, expected)
    matches = []
    for var, (name, method, symbol, end) in calls.items():
        line, owner = declarations[var]
        assert name == owner and bodies[method] == symbol and end >= line
        matches.append([line, name, end, symbol])
    return sorted(matches)


def webp_bindings(tree):
    # Header functions are repeated in many translation units. Each call
    # must refer to the matching definition in its own unit.
    definitions = {}
    wanted = {'VP8Clip8', 'MultHi', 'VP8YUVToR', 'VP8YUVToG', 'VP8YUVToB'}
    for node in nodes(tree):
        if node.get('type') != 'FunctionDefinition':
            continue
        name = (node.get('id') or {}).get('name')
        if name in wanted and node['_meta']['originalLocation']['sourcefile'].endswith('/src/dsp/yuv.h'):
            assert name not in definitions
            definitions[name] = node
    if not definitions:
        return []
    assert set(definitions) == wanted
    clip = definitions['VP8Clip8']
    assert [n['test']['operator'] for n in nodes(clip) if n.get('type') == 'ConditionalExpression'] == ['==', '<']
    assert [n['operator'] for n in nodes(clip) if n.get('type') == 'BinaryExpression'] == ['==', '&', '>>', '<']
    observed = []
    for channel, count in [('R', 2), ('G', 3), ('B', 2)]:
        name = 'VP8YUVTo' + channel
        targets = []
        for call in nodes(definitions[name]):
            if call.get('type') != 'CallExpression':
                continue
            callee = call['callee']
            target = callee['name']
            declaration = definitions[target]['_meta']['clang']
            assert callee['_meta']['clangDeclarationId'] == declaration['id']
            assert len(call['arguments']) == (1 if target == 'VP8Clip8' else 2)
            targets.append(target)
        assert targets == ['VP8Clip8'] + ['MultHi'] * count
        observed.append([name, targets])
    return observed


def prepare(project, db):
    build = obj(db)
    files = {str(Path(item['file']).relative_to(project)) for item in build}
    return dict(sources={name: digest(project/name) for name in sorted(files)}, db=digest(db), build=build)


def check(folder, project, db, engine, name, old, jobs):
    folder.mkdir(parents=True, exist_ok=True)
    root = folder / 'inputs.json'
    bulk = folder / 'bulk'
    code = sig(signature(engine))
    # Never attribute a dump (or its timings) to an Engine verified only later.
    if root.exists() or bulk.exists() or (folder/'comparison.json').exists():
        raise FileExistsError(f'Choose a new output directory for this run: {folder}')
    save(root, prepare(project, db))
    frozen = obj(root)
    assert frozen == prepare(project, db)
    room(folder)
    command(engine, db, project, '--dumpAllAST', bulk)
    manifest = obj(bulk/'manifest.json')
    commands = {identifiers(e if 'arguments' in e else dict(e, arguments=shlex.split(e['command']))): e['file']
                for e in frozen['build']}
    assert len(frozen['sources']) == len(commands) == len(frozen['build']) == (30 if name=='recast' else 117)
    assert manifest['language']=='c-cpp' and manifest['astBackend']=='clang'
    assert manifest['total']==manifest['completed']==len(manifest['results'])==len(commands)
    assert {r['entryId']:r['sourceFile'] for r in manifest['results']}==commands
    sites, prior, prev, witness = {}, {}, {}, {}
    if name == 'recast':
        plan = open_archive(PREVIOUS/'evidence/checks.tar.xz')
        inputs = obj(plan/'project-input.json')
        assert all(digest(project/f)==v for f,v in inputs['files'].items())
        sites = timer_sites(project, frozen['sources'])
        witness = inputs['witness']
        if old:
            prior = {v['entryId']:v for v in obj(old/'manifest.json')['results']}
            prev = {v['entry']:v for v in obj(plan/'project.json')['rows']}
            assert set(prior)==set(prev)==set(commands)
    meta = dict(engine=code, inputs=digest(root), manifest=digest(bulk/'manifest.json'), timerSites=sites,
                yuvHeader=digest(project/'src/dsp/yuv.h') if name=='webp' else None)

    def verify(row):
        key = row['entryId']
        source = row['sourceFile']
        relative = str(Path(source).relative_to(project))
        gaps = row['conversionDiagnostics']
        assert row['exitCode']==row['diagnostics']==0 and row['frontend']['actual']=='native'
        assert row['status']==('partial_conversion' if gaps else 'no_syntax_errors')
        data = payload(bulk,row)
        first = normalize(data, True)
        tree = json.loads(data)
        assert tree['type']=='CompileUnit' and tree['_meta']['clangBackend']['unsupported']==gaps
        record = dict(entry=key, source=relative, gaps=gaps, batch=first, batchSHA=sha(data))
        if name=='recast':
            expected = sites.get(relative,[])
            record['calls'] = check_calls(tree, source, witness.get(relative,[]))
            record['timers'] = timers(tree, source, expected)
            assert [t[:2] for t in record['timers']] == expected
            if old:
                priorData = payload(old,prior[key])
                before = normalize(priorData,True)
                assert before==prev[key]['after'] and sha(priorData)==prev[key]['raw'][1]
                record['before'] = before
                record['oldTimers'] = timers(json.loads(priorData), source, expected)
        else:
            record['color'] = webp_bindings(tree)
        with TemporaryDirectory(dir=folder) as tmp:
            dst = Path(tmp) / 'unit.json'
            command(engine, db, source, '--dumpAST', dst)
            single = dst.read_bytes()
            record.update(single=normalize(single,True), singleSHA=sha(single))
        assert record['batch']==record['single'],relative
        print(name,relative,'matched',flush=True)
        return record

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        rows=list(pool.map(verify,manifest['results']))
    assert code == sig(signature(engine)) and frozen==prepare(project,db)
    result = dict(**meta, rows=rows)
    save(folder/'comparison.json',result)
    print(name, summary(result), flush=True)


def summary(report):
    rows = report['rows']
    gaps = Counter()
    for row in rows:
        gaps.update(row['gaps'])
    result = dict(units=len(rows), matched=sum(r['batch']==r['single'] for r in rows), syntax=0,
                  partial=sum(bool(r['gaps']) for r in rows), gaps=dict(gaps))
    if report['yuvHeader']:
        colors=[row['color'] for row in rows if row['color']]
        result.update(colorUnits=len(colors), callCopies=sum(len(calls) for unit in colors for _,calls in unit))
    else:
        result.update(clampCalls=sum(len(r['calls']) for r in rows), timerUnits=len(report['timerSites']),
                      declarations=sum(map(len,report['timerSites'].values())), linked=sum(len(r['timers']) for r in rows))
        if 'before' in rows[0]:
            result.update(oldLinked=sum(len(r['oldTimers']) for r in rows),
                          treesChanged=sum(r['before']!=r['batch'] for r in rows))
    return result


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('name',choices=['recast','webp'])
    parser.add_argument('folder',type=Path)
    parser.add_argument('project',type=Path)
    parser.add_argument('db',type=Path)
    parser.add_argument('--engine',type=Path,default=Path('engine'))
    parser.add_argument('--old',type=Path,help='Optional saved Recast dump from the preceding run')
    parser.add_argument('--jobs',type=int,default=2,choices=range(1,5))
    a=parser.parse_args()
    check(a.folder.resolve(),a.project.resolve(),a.db.resolve(),a.engine.resolve(),a.name,
          a.old.resolve() if a.old else None,a.jobs)
