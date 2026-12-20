"""Reconstruct the recorded source overlays against the existing Engine Git object.
Only run on patches that you trust. This script uses a private temporary directory
and never applies a patch to the checkout. The offline score verifier runs no patch.
"""
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import tarfile, sys, subprocess, os, json, shutil, re
from reference import sha,digest,room
from recheck import sig,read,obj
from compare import signature

engine_head='db431928106a2ebbabbd9271ba003f5dc1e12efc'
submodule_head='6f10528fa45e98312279163ffefbcd25cb128758'
meta_head='d82858d2be570c0d897f63ea248caee5952d849e'
tool='native/clang-extractor/build/yasa-clang-extractor'
recorded='1fded703b130469c459db0073dbff393c9abe6304b67b6938c81b058963995c9'
versions=range(10)

def overlay(n):return ('be'+str(n) if n else 'baseline')+'.patch'

def verify(engine,evidence,raw=None,last=9):
    assert last in (9,10)
    patches={n:read(evidence/overlay(n)) for n in range(last+1)}
    names=set()
    for data in patches.values():
        fields=re.findall(rb'^diff --git a/([^ \n]+) b/([^ \n]+)$',data,re.M)
        assert len(fields)==data.count(b'diff --git ')>0
        for a,b in fields:
            name=a.decode()
            assert a==b and not Path(name).is_absolute() and '..' not in Path(name).parts
            assert name.startswith(('src/','test/','native/'))
            names.add(name)
    base=subprocess.check_output(['git','archive',engine_head,'--','src',*sorted(x for x in names if not x.startswith('src/'))],cwd=engine)
    records={}
    expected={}
    with TemporaryDirectory() as tmp:
        location=Path(tmp)
        room(location)
        ref=location/'head'
        with tarfile.open(fileobj=BytesIO(base)) as archive:
            archive.extractall(ref,filter='data')
        assert len(list((ref/'src').rglob('*.ts')))==363
        def measure(folder):
            files={str(f.relative_to(folder)):digest(f) for f in (folder/'src').rglob('*.ts')}
            files[tool]=recorded
            return files
        def apply(folder,patch):
            subprocess.run(['git','apply','--whitespace=error-all','--check','-'],input=patch,cwd=folder,check=True)
            subprocess.run(['git','apply','--whitespace=error-all','-'],input=patch,cwd=folder,check=True)
        root_signature=measure(ref)
        for n,patch in patches.items():
            dest=location/('v'+str(n))
            shutil.copytree(ref,dest)
            apply(dest,patch)
            hashes=measure(dest)
            if raw:
                checkout=raw/('be'+str(n)+'-root' if n else 'final23-root')/'engine'
                assert signature(checkout)==hashes
            expected[n]=hashes
            records[str(n)]=dict(patch=sha(patch),signature=sig(hashes),
                    modified={k:h for k,h in sorted(hashes.items()) if root_signature[k]!=h})
            if n not in (0,last):
                shutil.rmtree(dest)
        final='v'+str(last)
        delta=subprocess.run(['git','diff','--no-index','--binary','v0',final],capture_output=True,cwd=location)
        assert delta.returncode==1
        changes=delta.stdout.replace(b'a/v0/',b'a/').replace(('b/'+final+'/').encode(),b'b/')
        if raw:
            (evidence/'changes.patch').write_bytes(changes)
        assert read(evidence/'changes.patch')==changes
        apply(location/'v0',changes)
        assert measure(location/'v0')==expected[last]
        for name in names:assert digest(location/'v0'/name)==digest(location/final/name)
        if raw:
            assert signature(engine)==expected[last]
            assert subprocess.check_output(['git','diff','--binary'],cwd=engine)==patches[last]
        final_diff=[k for k in sorted(names) if ('--- a/'+k+'\n').encode() in changes]
        assert final_diff and all(k.startswith(('src/engine/','test/c-family/')) for k in final_diff)
    return dict(parent=meta_head,engine=engine_head,uast=submodule_head,extractor=recorded,
                sourceFileCount=363,versions=records,increment=sha(changes),files=final_diff)

if __name__=='__main__':
    original,where,*raw=sys.argv[1:]
    folder=Path(where).resolve()
    last=10 if (folder/overlay(10)).is_file() else 9
    version=verify(Path(original).resolve(),folder,Path(raw[0]) if raw else None,last)
    if raw:
        (folder/'versions.json').write_text(json.dumps(version,indent=2)+'\n')
    assert version==obj(folder/'versions.json')
    print('Verified all',last+1,'Engine source overlays and',len(version['files']),'changed files')
