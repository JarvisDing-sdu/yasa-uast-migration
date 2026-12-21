"""Reconstruct a local reference source directory without checking out a branch."""
from pathlib import Path
import argparse
import io
import os
import subprocess
import tarfile
from tempfile import TemporaryDirectory

from benchmark import PRIOR, BEFORE, AFTER, obj, digest, sig, signature
from evidence import DEST


def reconstruct(engine, root, baseline_only):
    old = PRIOR.parents[1]/'validation-20261221-semantics/evidence'
    snapshot = obj(old/'tests.json')
    record = obj(DEST/'versions.json')
    base = snapshot['base']
    assert digest(old/'changes.patch')==record['prior']==snapshot['patch']
    assert digest(DEST/'engine.patch')==record['incremental']
    assert root.is_dir() and not any(root.iterdir())
    inputs = ['src','package.json','tsconfig.json','tsconfig.change-impact.json','tools/change-impact',
              'test/c-family/analyzer','test/c-family/parser']
    source = subprocess.check_output(['git','-C',str(engine),'archive','--format=tar',base,'--',*inputs])
    with tarfile.open(fileobj=io.BytesIO(source)) as tf:
        tf.extractall(root, filter='data')
    env = {k:v for k,v in os.environ.items() if not k.startswith('GIT_')}
    env['GIT_CEILING_DIRECTORIES']=str(root.parent)
    for path, phase, index, target in [(old/'changes.patch','old',0,BEFORE),(DEST/'engine.patch','new',1,AFTER)]:
        for flag in [['--check'],[]]:
            subprocess.run(['git','apply','--no-index','--whitespace=error',*flag,str(path)],env=env,cwd=root,check=True)
        sources = {str(p.relative_to(root)):digest(p) for p in (root/'src').rglob('*.ts')}
        sources['native/clang-extractor/build/yasa-clang-extractor']=snapshot['extractor']
        assert sources==record[phase] and sig(sources)==target
        for name,hashes in record['tests'].items():
            actual = digest(root/name) if (root/name).exists() else None
            assert actual==hashes[index],name
        print(phase,len(sources)-1,'TS sources, recorded extractor,',target)
        if baseline_only:
            break
    if baseline_only:
        for name in ['deps','node_modules','native','resource']:
            (root/name).symlink_to((engine/name).resolve(strict=True),target_is_directory=True)
        assert sig(signature(root))==BEFORE


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--engine',type=Path,default=Path('engine'))
    p.add_argument('--prepare-baseline',type=Path,help='new empty directory for a reference CLI')
    a=p.parse_args()
    if a.prepare_baseline:
        a.prepare_baseline.mkdir(parents=True,exist_ok=False)
        reconstruct(a.engine.resolve(),a.prepare_baseline.resolve(),True)
    else:
        with TemporaryDirectory() as t:
            reconstruct(a.engine.resolve(),Path(t).resolve(),False)
