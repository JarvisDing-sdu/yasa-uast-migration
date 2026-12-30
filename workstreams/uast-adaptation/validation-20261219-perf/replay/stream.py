"""Lossless staging for large exports. Only handle manifest-confirmed closed files."""
from compression import zstd
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import json, os, re, shutil, subprocess, sys, time
if not __debug__:raise RuntimeError('assertions disabled')


def filename(d,row):
    f = row['output']
    assert f == row['entryId']+'.json' and re.fullmatch('[0-9a-f]{64}[.]json',f)
    path=d/f
    assert path.resolve()==path
    return path


def stage(d,command):
    root=Path(os.environ['D']).resolve()
    assert d.resolve()==d and not d.exists() and d.parent.parent==root and root.parent==Path('/tmp')
    assert command[command.index('--report')+1]==str(d) and '--dumpAllAST' in command
    proc=subprocess.Popen(command)
    manifest=d/'manifest.json'
    sizes={}
    try:
        while True:
            done=proc.poll() is not None
            if manifest.exists():
                # YASA atomically publishes results only after each file is closed.
                for row in json.loads(manifest.read_bytes())['results']:
                    if row['exitCode'] or row['entryId'] in sizes:continue
                    path=filename(d,row)
                    data=path.read_bytes()
                    packed=path.with_suffix('.json.zst')
                    with packed.open('xb') as out:
                        out.write(zstd.compress(data,level=1))
                    assert zstd.decompress(packed.read_bytes())==data
                    sizes[row['entryId']]={'bytes':len(data),'sha256':sha256(data).hexdigest(),'packed':packed.stat().st_size}
                    path.unlink()
                    del data
            if done:break
            if shutil.disk_usage(root).free < 2400*1024**2:
                raise RuntimeError("temporary storage reserve")
            time.sleep(.15)
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait()
    d.with_suffix('.packed.json').write_text(json.dumps(sizes))
    return proc.returncode


@contextmanager
def materialize(d,row):
    path=filename(d,row)
    if path.is_file():
        yield path
        return
    original=json.loads(d.with_suffix('.packed.json').read_bytes())[row['entryId']]
    packed=path.with_suffix('.json.zst')
    assert packed.is_file() and not packed.is_symlink()
    data=zstd.decompress(packed.read_bytes())
    assert len(data)==original['bytes'] and sha256(data).hexdigest()==original['sha256']
    with path.open('xb') as out:
        out.write(data)
    del data
    try:yield path
    finally:path.unlink()


def single_trees(folder):
    for row in json.loads((folder/'manifest.json').read_bytes())['results']:
        with materialize(folder,row) as file:
            yield row,json.loads(file.read_bytes())


if __name__=='__main__':
    mode=sys.argv[1]
    if mode=='previous':
        # The first seven projects share the earlier witness implementation.
        # Only adapt its tree reader, retaining the complete original assertions.
        sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'validation-20261219/replay'))
        import verify
        verify.trees=lambda run, project: single_trees(verify.D/run/project)
        verify.verify(sys.argv[2],sys.argv[3])
        raise SystemExit(0)
    if mode=='dump':
        raise SystemExit(stage(Path(sys.argv[2]),sys.argv[3:]))
    if mode!='check':raise SystemExit('use dump or check')
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'yasa-uast-adapter/scripts'))
    import check_dump
    original_check=check_dump.check_tree
    def restore_and_check(d,row):
        with materialize(d,row):
            return original_check(d,row)
    check_dump.check_tree=restore_and_check
    del sys.argv[1]
    raise SystemExit(check_dump.main())
