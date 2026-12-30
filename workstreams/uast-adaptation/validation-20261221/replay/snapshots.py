"""Verify exact snapshots, including the originally untracked TypeScript files."""
from io import BytesIO
from pathlib import Path
import subprocess
import tarfile
from tempfile import TemporaryDirectory

from readback import digest, here, obj, sig, signature
from receipts import baseline, release, validated, latest, readonly, experiment

BASE='906c7a83d9d86c63c96412b69767f89b6cb47a0d'
TESTS=('test/c-family/analyzer/test-c-expression-semantics.ts','test/c-family/parser/test-clang-uast.ts')
EXTRACTOR='native/clang-extractor/build/yasa-clang-extractor'
VERSIONS={'r9':baseline,'r10':release,'r11':validated,'r12':latest,'r13':readonly}
PATCHES={
    'r9':'fc2cab034fa56b11a66ccb812f3508c2fedfd6cc643181dcb44a9af9fc83082e',
    'r10':'734a295c7027ed8941a5351e6e940bedf1a67ed826a433ae7bc581865155027e',
    'r11':'915087d6f7f370fbcb8bfb9cdd619f855283c3bdfea4f78b6c8ccc64651d1de5',
    'r12':'518bc6c9c88a74264df8a2fd3dcf0e8e86f2c3bc6673eff6ccbb4b6938b5ed89',
    'r13':'cfec11e770d889e13d8458d62740e208aac693cbbc318d5e34e266219b128fe8',
}


def folder(revision):
    return experiment.here/'evidence' if revision=='r9' else here.parent/'evidence'/revision


def check(engine=None):
    previous={}
    changes={}
    extractor=None
    for rev,expected in VERSIONS.items():
        root=folder(rev)
        code=obj(root/'engine.json')
        assert sig(code)==expected and digest(root/'changes.patch')==PATCHES[rev],rev
        if previous:
            assert extractor==code[EXTRACTOR]
            changes[rev]=sorted(k for k in set(previous)|set(code) if previous.get(k)!=code.get(k))
        previous=code
        extractor=code[EXTRACTOR]
    assert changes['r13']==['src/engine/analyzer/c-family/c/c-analyzer.ts']
    if engine:
        assert signature(engine)==previous
        subprocess.run(['git','apply','--reverse','--check',str(folder('r13')/'changes.patch')],cwd=engine,check=True)
    return dict(engine_base=BASE,extractor=extractor,fingerprints=VERSIONS,patch_sha256=PATCHES,changed_files=changes)


def reconstruct(engine):
    """Apply each full overlay separately to a throw-away copy of only src and the two tests."""
    check(engine)
    data=subprocess.check_output(['git','archive','--format=tar',BASE,'--','src',*TESTS],cwd=engine)
    results={}
    for rev in VERSIONS:
        with TemporaryDirectory() as tmp:
            target=Path(tmp)
            with tarfile.open(fileobj=BytesIO(data),mode='r:') as repo:
                repo.extractall(target,filter='data')
            subprocess.run(['git','apply','--whitespace=error',str(folder(rev)/'changes.patch')],cwd=target,check=True)
            code=obj(folder(rev)/'engine.json')
            assert code.pop(EXTRACTOR)==digest(engine/EXTRACTOR)
            source={str(p.relative_to(target)):digest(p) for p in (target/'src').rglob('*.ts')}
            assert code==source,rev
            results[rev]={p:digest(target/p) for p in TESTS}
            if rev=='r13':assert results[rev]=={p:digest(engine/p) for p in TESTS}
    return results


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('engine',type=Path)
    print('Reconstructed',', '.join(reconstruct(p.parse_args().engine.resolve())))
