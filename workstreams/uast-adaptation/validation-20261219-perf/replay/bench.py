"""Four counterbalanced command pairs per development target, fresh directories.
Use only the explicitly selected prepared snapshots. No automatic reruns on errors.
"""
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone

if not __debug__:
    raise RuntimeError("Do not disable the independent assertions")
D = Path(os.environ['D']).resolve()
ROOT = Path(os.environ['ROOT']).resolve()
here = Path(__file__).resolve().parent
out = D/'formal'
projects = 'haru xlsx webp recast geographic spatial taglib zxing flatbuffers bullet'.split()
editions = {'base': ('base-engine', 'native-original', 'baseline'),
            'candidate': ('candidate-root/engine', 'native-v6', 'candidate')}

def hashfile(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def reserve():
    if shutil.disk_usage(ROOT).free < 2*1024**3 or shutil.disk_usage(D).free < 3500*1024**2:
        raise RuntimeError('Insufficient disk reserve, existing measurements preserved')

def stamp():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')

def basepath(edition):
    return D/('bench-'+edition)/'engine'

def reference(p, edition):
    prev = 'dev0' if p in ('webp','spatial','flatbuffers') else 'before'
    return D/(prev if edition=='base' else 'candidate')/p

def write(file, value):
    with file.open('x') as f:
        json.dump(value,f,sort_keys=True,separators=(',',':'))

def treehash(src):
    return hashlib.sha256(json.dumps([(str(f.relative_to(src)),hashfile(f))
        for f in sorted(src.rglob('*')) if f.is_file()],separators=(',',':')).encode()).hexdigest()

def prepare():
    reserve()
    out.mkdir()
    info = {}
    for edition,(source,helper,patch) in editions.items():
        start = D/source
        dest = basepath(edition)
        dest.mkdir(parents=True)
        shutil.copytree(start/'src',dest/'src')
        for f in ['tsconfig.json','package.json']:
            shutil.copy2(start/f,dest/f)
        for name in ['deps','resource','node_modules']:
            (dest/name).symlink_to((start/name).resolve(),target_is_directory=True)
        native = dest/'native/clang-extractor/build'
        native.mkdir(parents=True)
        for binary in ['yasa-clang-extractor','yasa-clang-driver']:
            shutil.copy2(D/helper/'clang-extractor/local'/binary,native/binary)
        assert treehash(start/'src') == treehash(dest/'src')
        info[edition] = dict(source=treehash(dest/'src'),patch=hashfile(D/(patch+'.patch')),
            helper=hashfile(native/'yasa-clang-extractor'),driver=hashfile(native/'yasa-clang-driver'),
            config=hashfile(dest/'tsconfig.json'),package=hashfile(dest/'package.json'))
    for key in ['config','driver','package']:
        assert info['base'][key] == info['candidate'][key]
    write(out/'inputs.json', dict(versions=info, start=stamp(), projects=projects,
        pairs=[['base','candidate'],['candidate','base']]*2, workers=4,
        clock='/usr/bin/time -f "%e %U %S %M"', storage='fresh report, same temporary filesystem'))
    for p in projects:
        db = D/(p+'-build')/'compile_commands.json'
        records = {}
        for line in json.loads(db.read_bytes()):
            argv = line['arguments'] if 'arguments' in line else shlex.split(line['command'])
            raw = json.dumps([line['directory'],line['file'],argv],ensure_ascii=False,separators=(',',':'))
            key = hashlib.sha256(raw.encode()).hexdigest()
            assert key not in records
            records[key] = dict(directory=line['directory'],file=line['file'],argv=argv)
        for edition in editions:
            assert hashfile(db) == reference(p,edition).with_suffix('.db.sha').read_text().split()[0]
            assert set(records)==set(json.loads(reference(p,edition).with_suffix('.hashes.json').read_bytes()))
        write(D/('bench-'+p+'.inputs'),records)
    print('Prepared and verified', info,flush=True)

def trial(project,pair,slot,edition,info):
    reserve()
    name = f'{project}-{pair}-{slot}-{edition}'
    result = out/(name+'.json')
    assert not result.exists()
    cwd = basepath(edition)
    db = D/(project+'-build')/'compile_commands.json'
    original = reference(project,edition)
    assert hashfile(db) == original.with_suffix('.db.sha').read_text().split()[0]
    assert hashfile(cwd/'native/clang-extractor/build/yasa-clang-extractor') == info['versions'][edition]['helper']
    temp = Path(tempfile.mkdtemp(dir=D, prefix='trial-'+name+'-'))
    report = temp/'out'
    args=['node','--import','tsx','src/main.ts','--language','c-cpp','--sourcePath',str(D/project),
          '--compileCommands',str(db),'--dumpAllAST','--report',str(report),'--workerCount','4']
    record = dict(project=project,pair=pair,slot=slot,edition=edition,reference=original.parent.name,
        db_sha256=hashfile(db),cmd=args,start=stamp(),loadavg=os.getloadavg())
    try:
        with (temp/'log').open('wb') as output:
            subprocess.run(['/usr/bin/time','-f','%e %U %S %M','-o',str(temp/'time'),*args],
                           cwd=cwd,stdout=output,stderr=subprocess.STDOUT,check=True,timeout=900)
        wall,user,system,rss=(temp/'time').read_text().split()
        record.update(wall=float(wall),user=float(user),system=float(system),maxrss_kib=int(rss),end=stamp())
        check = subprocess.check_output(['node',str(here/'check_trial.cjs'),str(report),str(original),
            edition,str(D/('bench-'+project+'.inputs'))],timeout=900)
        record.update(json.loads(check))
        write(result,record)
    except Exception as exc:
        write(out/(name+'.failed.json'),dict(record,error=str(exc),workdir=str(temp),
            tail=(temp/'log').read_bytes()[-1500:].decode(errors='replace')))
        raise
    print(name,wall,'s',record['count'],'verified',record['different'],'differences',flush=True)
    # Only this newly-created trial directory is removed after all roots passed.
    assert temp.parent==D and temp.name.startswith('trial-'+name+'-') and not temp.is_symlink()
    shutil.rmtree(temp)

def run():
    info=json.loads((out/'inputs.json').read_bytes())
    assert not list(out.glob('*.failed.json'))
    for edition in editions:
        assert treehash(basepath(edition)/'src') == info['versions'][edition]['source']
    for pair,order in enumerate(info['pairs'],1):
        for p in projects:
            for slot,edition in enumerate(order,1):
                result = out/f'{p}-{pair}-{slot}-{edition}.json'
                if result.exists():
                    # Only for resuming after a clean stop between commands.
                    r=json.loads(result.read_bytes())
                    assert r['project']==p and r['edition']==edition and len(r['records'])==r['count']
                    continue
                trial(p,pair,slot,edition,info)
    for edition in editions:
        assert treehash(basepath(edition)/'src') == info['versions'][edition]['source']

if __name__=='__main__':
    if sys.argv[1:]==['prepare']:
        prepare()
    elif sys.argv[1:]==['run']:
        run()
    else:
        raise SystemExit('Use bench.py prepare, then bench.py run')
