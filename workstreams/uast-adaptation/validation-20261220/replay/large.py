"""Use the ordinary CLI for each entry even when dumps exceed V8's string limit."""
from collections import Counter
from compression import zstd
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json, os, re, shutil, subprocess, sys
from freeze import D, entry_id, digest
from check_projects import verify_input
from wide import fingerprint, packed, parse, verify_tables

def load(p):
    return json.loads(p.read_bytes())

def save(p, obj):
    with p.open('x') as out:
        json.dump(obj, out)

def verify_root(folder, engine):
    assert folder.resolve() == folder and folder.parent.parent == D
    for path in [D, engine, Path.cwd()]:
        assert shutil.disk_usage(path).free > 2*1024**3
    for line in (folder.parent/'mapper.sha').read_text().splitlines():
        h, file = line.split()
        assert digest(engine/file)==h

def batch(folder, rows):
    out = {}
    saved = load(folder.with_suffix('.packed.json'))
    for row in rows:
        key = row['entryId']
        assert row['exitCode']==0 and key not in out
        assert row['output']==key+'.json' and re.fullmatch('[0-9a-f]{64}',key)
        raw = packed(folder/(key+'.json.zst'))
        assert len(raw)==saved[key]['bytes'] and sha256(raw).hexdigest()==saved[key]['sha256']
        out[key]=fingerprint(raw)
        del raw
    assert set(out)==set(saved)
    return out

def compare(engine, folder, rows, db):
    hashes = load(folder.with_suffix('.hashes.json'))
    archive = folder.parent / 'single' / folder.name
    archive.mkdir(parents=True,exist_ok=True)
    counts = Counter(r['sourceFile'] for r in rows)
    records = {entry_id(r):r for r in load(db)}
    assert set(records)==set(hashes)=={r['entryId'] for r in rows} and len(records)==len(rows)
    assert digest(db)==folder.with_suffix('.db.sha').read_text().split()[0]
    results = []
    for i,row in enumerate(rows):
        verify_root(folder,engine)
        key, file = row['entryId'],row['sourceFile']
        with TemporaryDirectory(dir=D) as tmp:
            out = Path(tmp)/'single.json'
            command = ['node','--import','tsx','src/main.ts','--language','c-cpp','--dumpAST',
                       '--sourcePath',file,'--compileCommands',str(db),'--report',str(out)]
            if counts[file]>1:
                command.extend(['--cCompileEntry',key])
            print(i+1,Path(file).name,flush=True)
            subprocess.run(command,cwd=engine,check=True,timeout=900,stdout=subprocess.DEVNULL)
            raw = out.read_bytes()
        actual = fingerprint(raw)['sha256']
        tree = parse(raw)
        verify_input(tree,row,records[key],db)
        expected = hashes[key]['sha256']
        rec = dict(entry=key, file=str(Path(file).relative_to(D)),single=actual,bulk=expected,
                   pch=row['timings'].get('expandedPchUnits',0),equal=actual==expected,
                   diagnostics=tree['_meta']['clangBackend']['unsupported'])
        if folder.name=='exr' and Path(file).name in ('internal_dwa.c','ImfDwaCompressor.cpp'):
            rec['tables']=verify_tables(tree)
        del tree
        if actual!=expected:
            dest=archive/(key+'.json.zst')
            with dest.open('xb') as f:
                f.write(zstd.compress(raw,level=2))
            assert packed(dest)==raw
        del raw
        results.append(rec)
    return dict(total=len(results),diff=sum(not r['equal'] for r in results),
                pch=sum(r['pch']>0 for r in results),results=results)

if __name__=='__main__':
    mode, run, project = sys.argv[1:]
    assert re.fullmatch(r'[a-zA-Z0-9_-]+',run) and re.fullmatch(r'[a-z0-9]+',project)
    folder = D/run/project
    engine = Path(os.environ['ROOT'])/'engine'
    verify_root(folder,engine)
    rows = load(folder/'manifest.json')['results']
    assert int(folder.with_suffix('.strict.code').read_text()) in (0,3)
    if mode=='hash':
        output = batch(folder,rows)
        dest = folder.with_suffix('.hashes.json')
        if dest.exists():
            assert output==load(dest), 'Python vs JS normalization'
        else:
            save(dest,output)
        print(run, project, len(rows), digest(dest))
    elif mode=='single':
        out = compare(engine,folder,rows,D/(project+'-build')/'compile_commands.json')
        verify_root(folder,engine)
        (D/'review').mkdir(exist_ok=True)
        save(D/'review'/f'{run}-single-{project}.json',out)
        print(run,project,len(rows),out['diff'],'different')
    else:
        raise ValueError(mode)
