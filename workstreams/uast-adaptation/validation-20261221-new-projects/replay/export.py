"""Run a complete, unmodified dumpAllAST command. Compress only published results."""
import argparse
from compression import zstd
import json
import os
from pathlib import Path
import subprocess
import time
import signal

from scope import PLAN, FINAL, digest, obj, require_space, save, sha, sig, signature, snapshot, verify
from comparison import compare


def command(db,source,destination,flag,workers=1):
    return ['node','--import','tsx','src/main.ts','--language','c-cpp','--astBackend','clang',
            '--sourcePath',str(source),'--compileCommands',str(db),'--workerCount',str(workers),
            flag,'--report',str(destination)]


def compact(directory, row):
    path = directory/(row['entryId']+'.json')
    assert path.name == row['output'] and path.resolve().parent==directory and not path.is_symlink()
    # No partial file is read. compiler-dump.ts publishes each successful
    # entry only after close. Do not modify entries used by another export.
    data = path.read_bytes()
    encoded = path.with_suffix('.json.zst')
    with encoded.open('xb') as stream:
        stream.write(zstd.compress(data,level=2))
    assert zstd.decompress(encoded.read_bytes())==data
    path.unlink()
    return [len(data),sha(data),encoded.stat().st_size]


def export(work, engine, name, workers, isolated=False, repeat=False):
    target=work/'receipts'/name
    meta, commands = verify(target)
    engine, expected, keyname, records=compare(engine,work,name,isolated)
    if repeat:
        assert not isolated and name in ('libxmp','sndfile','hdf5')
        keyname += '-repeat'
        records=work/'body-check'/keyname
        records.mkdir(exist_ok=True,parents=True)
    root=Path(meta['root'])
    batch=work/'batch'/keyname
    batch.parent.mkdir(exist_ok=True)
    receipt=records/'export.json'
    if receipt.exists() or batch.exists():
        raise FileExistsError(batch)
    require_space(work)
    assert sig(signature(engine))==expected and meta['engine']==FINAL
    assert snapshot(root,obj(target/'target.json'))==meta['files']
    cmd=command(target/'target.json',root,batch,'--dumpAllAST',workers)
    start=time.monotonic()
    record=dict(scope=digest(target/'scope.json'),engine=expected,command=cmd,outputs={})
    with (records/'export.log').open('xb') as log:
        proc=subprocess.Popen(cmd,cwd=engine,stdout=log,stderr=subprocess.STDOUT,start_new_session=True,
                              env=dict(os.environ,TMPDIR=str(work)))
        try:
            last=-1
            while True:
                done=proc.poll() is not None
                manifest=batch/'manifest.json'
                if manifest.exists():
                    m=obj(manifest)
                    assert m['total']==len(commands) and m['completed']==len(m['results'])
                    for row in m['results']:
                        key=row['entryId']
                        assert key in commands and row['sourceFile']==commands[key]['file']
                        if not row.get('output') or key in record['outputs']:
                            continue
                        record['outputs'][key]=compact(batch,row)
                    if last!=m['completed']//20 or done:
                        last=m['completed']//20
                        print(name,m['completed'],'of',m['total'],'compressed MiB',
                              sum(v[2] for v in record['outputs'].values())//1048576,flush=True)
                if done:
                    break
                require_space(work)
                if time.monotonic()-start > 7200:
                    raise TimeoutError(name)
                time.sleep(0.25)
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGTERM)
                proc.wait(timeout=30)
            record.update(exit=proc.returncode,wallSeconds=round(time.monotonic()-start,3))
            save(receipt,record)
    if not (batch/'manifest.json').exists():
        raise RuntimeError((records/'export.log').read_text()[-800:])
    (records/'manifest.json').write_bytes((batch/'manifest.json').read_bytes())
    assert sig(signature(engine))==expected
    assert snapshot(root,obj(target/'target.json'))==meta['files']
    print(name,'exit',record['exit'],'elapsed',record['wallSeconds'],'exported',len(record['outputs']),
          'of',len(commands),flush=True)
    assert m['completed']==m['total'] and len(set(r['entryId'] for r in m['results']))==len(commands)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('work',type=Path)
    ap.add_argument('names',nargs='+',choices=PLAN)
    ap.add_argument('--engine',type=Path,default=Path('engine'))
    ap.add_argument('--isolated',action='store_true',help='test the four Jolt flags in a disposable copy')
    ap.add_argument('--repeat',action='store_true',help='repeat a C library in separate files for header validation')
    ap.add_argument('--workers',type=int,default=3,choices=range(1,7))
    args=ap.parse_args()
    for project in args.names:
        export(args.work.resolve(),args.engine.resolve(),project,args.workers,args.isolated,args.repeat)
