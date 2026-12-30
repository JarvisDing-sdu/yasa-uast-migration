"""Cross-check Recast bulk dumps against single-unit dumps and concrete rcClamp call sites."""
import argparse
import json
from collections import Counter
from compression import zstd
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import shlex
import subprocess
from tempfile import TemporaryDirectory

from freeze import HERE, digest, obj, room, save, sig, signature
from bundle import open_archive
from identity import normalize
from readback import identifiers, sha
from receipts import readonly


def nodes(value):
    if isinstance(value, list):
        for part in value:
            yield from nodes(part)
    if isinstance(value, dict):
        yield value
        for key, part in value.items():
            if key not in ('_meta','loc'):
                yield from nodes(part)


def check_calls(unit, source, expected):
    if not expected:
        return []
    definitions = {}
    for f in nodes(unit):
        if f.get('type') == 'FunctionDefinition' and (f.get('id') or {}).get('name') == 'rcClamp':
            meta = f['_meta']
            loc = meta['originalLocation']
            assert loc['sourcefile'].endswith('/Recast/Include/Recast.h') and loc['start']['line'] == 679
            tests = [n['test'] for n in nodes(f) if n.get('type') == 'ConditionalExpression']
            assert len(tests)==2 and [n.get('operator') for n in tests] == ['<','>']
            assert all(n['type']=='BinaryExpression' for n in tests)
            definitions[meta['clang']['id']] = meta['clang']['type']
    calls = []
    for n in nodes(unit):
        if n.get('type') != 'CallExpression' or (n.get('callee') or {}).get('name') != 'rcClamp':
            continue
        origin = n['_meta']['originalLocation']
        if origin['sourcefile'] != source:
            continue
        callee = n['callee']['_meta']
        target = definitions[callee['clangDeclarationId']]
        assert target == callee['clang']['type'] and len(n['arguments']) == 3
        calls.append([origin['start']['line'],target])
    assert sorted(line for line,_ in calls)==expected, (source,calls,expected)
    return sorted(calls)


def payload(folder, entry):
    path = folder/entry['output']
    assert path.name == entry['entryId'] + '.json' and path.parent == folder
    if path.is_file():
        return path.read_bytes()
    return zstd.decompress(path.with_suffix('.json.zst').read_bytes())


def command(engine, db, path, flag, dest):
    cmd = ['node','--import','tsx','src/main.ts','--language','c-cpp','--astBackend','clang',
           '--sourcePath',str(path),'--compileCommands',str(db),flag,'--report',str(dest)]
    result = subprocess.run(cmd, cwd=engine, capture_output=True, text=True, timeout=300)
    assert not result.returncode,(path,result.stderr[-600:])
    return cmd


def restore_plan(root, project, db):
    # Rebind an archived source selection to a local build. A new database
    # gets its own digest, even if it selects exactly the same source files.
    bank = open_archive(HERE.parent/'evidence/checks.tar.xz')
    old = obj(bank/'project-input.json')
    assert all(digest(project/f)==h for f,h in old['files'].items())
    previous = Path(obj(bank/'recast13/manifest.json')['sourcePath'])
    files = sorted(str(Path(e['file']).relative_to(previous)) for e in old['build'])
    build = obj(db)
    assert files == sorted(str(Path(e['file']).relative_to(project)) for e in build)
    payload = dict(old, build=build, compileCommands=digest(db))
    with root.open('x') as f:
        f.write(json.dumps(payload, sort_keys=True, indent=2)+'\n')


def check(work, project, db, base, engine, reuse, jobs):
    root = work/'project-input.json'
    if not root.exists() and not reuse:
        restore_plan(root,project,db)
    src = obj(root)
    assert digest(db)==src['compileCommands'] and obj(db)==src['build']
    assert all(digest(project/f)==h for f,h in src['files'].items())
    commands = {identifiers(e if 'arguments' in e else
                            dict(e,arguments=shlex.split(e['command']))): e['file'] for e in src['build']}
    assert len(commands)==len(src['build'])==len(set(commands.values()))==30
    code = sig(signature(engine))
    assert sig(signature(base))==readonly
    manifests = []
    for folder,version in [(work/'recast13',base),(work/'recast14',engine)]:
        if not reuse:
            room(work)
            assert not folder.exists()
            command(version,db,project,'--dumpAllAST',folder)
        meta = obj(folder/'manifest.json')
        assert meta['coverage']=='compilation_database_entries' and meta['language']=='c-cpp' and meta['astBackend']=='clang'
        assert meta['total']==meta['completed']==len(meta['results'])==len(commands)
        assert {r['entryId']:r['sourceFile'] for r in meta['results']} == commands
        manifests.append({r['entryId']:r for r in meta['results']})

    def verify(entry):
        source = commands[entry]
        relative = str(Path(source).relative_to(project))
        stamps, raw = [], []
        for group,folder in zip(manifests,('recast13','recast14'),strict=True):
            row = group[entry]
            assert row['exitCode']==0 and row['diagnostics']==0 and row['frontend']['actual']=='native'
            gaps = row['conversionDiagnostics']
            assert row['status']==('partial_conversion' if gaps else 'no_syntax_errors')
            data = payload(work/folder,row)
            stamps.append(normalize(data,True))
            raw.append(sha(data))
        assert stamps[0]==stamps[1] and gaps==manifests[0][entry]['conversionDiagnostics'],relative
        tree = json.loads(data)
        assert tree['type']=='CompileUnit' and tree['_meta']['clangBackend']['unsupported']==gaps
        calls = check_calls(tree,source,src['witness'].get(relative,[]))
        with TemporaryDirectory(dir=work) as tmp:
            dst = Path(tmp)/'unit.json'
            command(engine,db,source,'--dumpAST',dst)
            body = dst.read_bytes()
            single = normalize(body,True)
            assert single == stamps[1],relative
            raw.append(sha(body))
        print('matched',relative,len(calls),'calls',flush=True)
        return dict(source=relative, entry=entry, calls=calls, gaps=gaps, raw=raw,
                    before=stamps[0],after=stamps[1],single=single)

    # Verify the sites with direct semantic witnesses before the remaining files.
    ordered = sorted(commands,key=lambda k:str(Path(commands[k]).relative_to(project)) not in src['witness'])
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        rows = list(pool.map(verify,ordered))
    counts=Counter()
    for r in rows:
        counts.update(r['gaps'])
    assert sig(signature(engine))==code and sig(signature(base))==readonly and digest(db)==src['compileCommands']
    assert all(digest(project/f)==h for f,h in src['files'].items())
    summary=dict(commands=len(rows),syntax=0,partial=sum(bool(r['gaps']) for r in rows),
                 counts=dict(counts),witnesses=sum(len(r['calls']) for r in rows))
    print(summary)
    save(work/'project.json',dict(inputs=digest(root),baseline=readonly,engine=code,rows=rows,summary=summary))


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('--project',type=Path,required=True)
    p.add_argument('--db',type=Path,required=True)
    p.add_argument('--base',type=Path,required=True)
    p.add_argument('--engine',type=Path,default=Path('engine'))
    p.add_argument('--reuse',action='store_true')
    p.add_argument('--jobs',type=int,default=2,choices=range(1,4))
    a=p.parse_args()
    check(a.work.resolve(),a.project.resolve(),a.db.resolve(),a.base.resolve(),a.engine.resolve(),a.reuse,a.jobs)
