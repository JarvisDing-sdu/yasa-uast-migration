"""Audit each batch, corresponding single-file receipts and source-level witnesses."""
from collections import Counter
from compression import zstd
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json, os, subprocess, sys
from freeze import D, inputs, entry_id, digest, here
from check_projects import verify_input
from contracts import CASES
from wide import parse, verify_tables

def read(path):
    return json.loads(path.read_bytes())

def check_project(scope, engine, run, project):
    source, contract = CASES[project]
    target = D / project / source
    folder = D / run / project
    db = D / (project + '-build/compile_commands.json')
    archived = read(scope)
    assert archived['witness'] == digest(here / 'expect.md')
    assert archived['projects'][project] == inputs(project)
    assert digest(scope) == (folder.parent/'inputs.sha').read_text().split()[0]
    assert digest(db) == folder.with_suffix('.db.sha').read_text().split()[0]
    for line in (folder.parent/'mapper.sha').read_text().splitlines():
        sha, file = line.split()
        assert digest(engine / file) == sha, file
    entries = {entry_id(row):row for row in read(db)}
    manifest = read(folder/'manifest.json')
    rows = manifest['results']
    assert manifest['language']=='c-cpp' and manifest['astBackend']=='clang'
    assert len(entries)==len(rows)==manifest['total']==manifest['completed']
    assert set(entries)=={r['entryId'] for r in rows}
    packed = read(folder.with_suffix('.packed.json'))
    assert set(packed)=={r['entryId'] for r in rows if not r['exitCode']}
    strict = None
    singles, proofs, hashes = {}, {}, {}
    if len(packed)==len(entries):
        strict = int(folder.with_suffix('.strict.code').read_text())
        report = read(folder.with_suffix('.out'))
        assert report['verified_roots']==len(entries) and not report['issues']
        assert report['syntax_diagnostics']==0
        assert strict == (3 if report['conversion_occurrences'] else 0)
        hashes = read(folder.with_suffix('.hashes.json'))
        single = read(D / 'review' / f'{run}-single-{project}.json')
        singles = {r['entry']: r for r in single['results']}
        assert set(entries)==set(singles)==set(hashes) and single['total']==len(entries)
        proofs = {r['entry']:r for r in read(D/'review'/f'{run}-structure-{project}.json')}
        assert set(proofs)=={k for k,r in singles.items() if not r['equal']} and len(proofs)==single['diff']

    evidence, witnesses, gaps = [], [], Counter()
    for row in rows:
        key = row['entryId']
        record = entries[key]
        path = Path(record['file'])
        assert row['sourceFile']==str(path)
        item = dict(entry=key,file=str(path.relative_to(D)),language=row['language'],status=row['status'])
        evidence.append(item)
        if row['exitCode']:
            assert row['status']=='failed' and not row['output']
            item.update(error=row['error'])
            continue
        assert row['output']==key+'.json' and row['diagnostics']==0
        raw = zstd.decompress((folder/(key+'.json.zst')).read_bytes())
        assert len(raw)==packed[key]['bytes'] and sha256(raw).hexdigest()==packed[key]['sha256']
        tree = parse(raw)
        if project=='exr' and path.name in ('internal_dwa.c', 'ImfDwaCompressor.cpp'):
            item['tables'] = verify_tables(tree)
        del raw
        verify_input(tree, row, record, db)
        frontend = row['frontend']
        assert frontend==tree['_meta']['compilerDump']['frontend']
        if frontend['actual']!='native':
            assert frontend['actual']=='cli-fallback' and frontend['requested']=='auto'
            assert frontend['reason']=='Native contract exceeds the bounded JSON input budget'
            item['fallback']=frontend['reason']
        reasons = row['conversionDiagnostics']
        assert row['status']==('partial_conversion' if reasons else 'no_syntax_errors')
        gaps.update(reasons)
        item.update(raw=packed[key]['sha256'],native=frontend['actual']=='native',
                    syntax=row['diagnostics'],root=tree['type'],gaps=reasons)
        if singles:
            receipt = singles[key]
            assert receipt['file']==item['file'] and receipt['diagnostics']==reasons
            assert receipt['bulk']==hashes[key]['sha256']
            assert receipt['equal']==(receipt['single']==receipt['bulk'])
            item.update(bulk=receipt['bulk'],single=receipt['single'],pch=receipt['pch'])
            if not receipt['equal']:
                diff = proofs[key]
                assert diff['single']==item['single'] and diff['bulk']==item['bulk']
                if diff['match']:
                    a,b = diff['proof']
                    assert a['hash']==b['hash'] and not diff['changes']
                    item['equivalent'] = a['hash']
                else:
                    item['difference'] = diff.get('failure') or list(diff['changes']) or ['order or bindings']
        if path==target:
            assert not witnesses
            witnesses=contract(tree, path)
            assert witnesses
            # Run a fresh CLI export for the witness, even if the all-file
            # comparison already found equivalent structures.
            with TemporaryDirectory(dir=D) as tmp:
                out = Path(tmp)/'single.json'
                cmd = ['node','--import','tsx','src/main.ts','--language','c-cpp','--dumpAST',
                       '--sourcePath',str(path),'--compileCommands',str(db),'--report',str(out)]
                if sum(r['file']==str(path) for r in entries.values())>1:
                    cmd.extend(['--cCompileEntry',key])
                subprocess.run(cmd,cwd=engine,check=True,timeout=180,stdout=subprocess.DEVNULL)
                other=read(out)
                verify_input(other,row,record,db)
                assert witnesses==contract(other,path)
                item.update(witness=witnesses,singleWitnessSHA256=digest(out))
        del tree
    assert witnesses
    if strict is not None:
        assert gaps==report['conversion_occurrences']
    return dict(run=run, project=project, gates=strict, witness=witnesses, results=evidence)

if __name__=='__main__':
    scope = Path(sys.argv[1])
    engine = Path(os.environ['ROOT'])/'engine'
    for arg in sys.argv[2:]:
        run, project = arg.split('/')
        audit = check_project(scope,engine,run,project)
        out = D/run/'audit'
        out.mkdir(exist_ok=True)
        with (out/(project+'.json')).open('x') as f:
            json.dump(audit,f,indent=2)
        rows=audit['results']
        print(arg,len(rows),'units',len(audit['witness']),'witnesses',
              sum('difference' in r for r in rows),'differences',flush=True)
