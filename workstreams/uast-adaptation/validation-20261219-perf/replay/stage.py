"""Prepare isolated source copies and native binaries for a new reproduction.

Only reads the current checkout. No git checkout, reset, worktree or installation.
"""
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from zipfile import ZipFile
import tarfile
from bench import D, ROOT, editions, treehash, hashfile, reserve

HERE=Path(__file__).resolve().parent
ENGINE=ROOT/'engine'
EVIDENCE=HERE.parent/'evidence'

def prepare_sources():
    reserve()
    archive=EVIDENCE/'records.zip'
    expected,= [line.split()[0] for line in (EVIDENCE/'SHA256SUMS').read_text().splitlines()
                if line.endswith('  records.zip')]
    if hashfile(archive)!=expected:
        raise RuntimeError('Run check_records.py on a consistent archive first')
    with ZipFile(archive) as z:
        env=json.loads(z.read('results.json'))['environment']
        settings=json.loads(z.read('formal/inputs.json'))['versions']
        for edition,(folder,helper,patch) in editions.items():
            dest=D/folder
            dest.mkdir(parents=True,exist_ok=False)
            blob=subprocess.check_output(['git','-C',str(ENGINE),'archive',env['engine'],
                'src','native','test/c-family','tsconfig.json','package.json'])
            with tarfile.open(fileobj=io.BytesIO(blob)) as tar:
                tar.extractall(dest,filter='data')
            diff=D/(patch+'.patch')
            with diff.open('xb') as out:
                out.write(z.read('patches/'+diff.name))
            assert hashfile(diff)==settings[edition]['patch']
            for flags in [['--check'],[]]:
                subprocess.run(['git','apply',*flags,str(diff)],cwd=dest,check=True)
            for key in ['resource','deps','node_modules']:
                src=ENGINE/key
                assert src.is_dir(), 'Set up the normal Engine dependencies first'
                (dest/key).symlink_to(src,target_is_directory=True)
            assert treehash(dest/'src')==settings[edition]['source'], edition
            assert hashfile(dest/'package.json')==settings[edition]['package']
            assert hashfile(dest/'tsconfig.json')==settings[edition]['config']
            (D/helper).symlink_to(dest/'native',target_is_directory=True)
            print(edition,'verified source snapshot',settings[edition]['source'])
    (D/'baseline-root').mkdir()
    (D/'baseline-root/engine').symlink_to(D/'base-engine',target_is_directory=True)

def build():
    reserve()
    llvm=Path(os.environ.get('LLVM_PREFIX',ROOT/'runtime/llvm-23.1.8')).resolve()
    inc=Path(os.environ.get('LLVM_INCLUDE',llvm/'include')).resolve()
    cc=Path(os.environ['CC'])
    cxx=Path(os.environ['CXX'])
    driver=ENGINE/'native/clang-extractor/build/yasa-clang-driver'
    if not (inc/'clang/AST/ASTContext.h').is_file() or not driver.is_file():
        raise RuntimeError('Specify LLVM_INCLUDE with Clang headers and build the paired driver in Engine')
    def value(flag):
        return subprocess.check_output([cc,flag],text=True).strip()
    flags=['-O3','-DNDEBUG','-std=c++17','-isystem',str(inc),
           f'-DYASA_DRIVER_REALPATH="{cc.resolve()}"',
           f'-DYASA_DEFAULT_TARGET="{value("-dumpmachine")}"',
           f'-DYASA_RESOURCE_DIR="{value("-print-resource-dir")}"']
    for edition,(folder,helper,_) in editions.items():
        src=D/folder/'native/clang-extractor'
        out=src/'local'
        out.mkdir()
        (src/'build').mkdir()
        objects=[]
        for name in ['metadata','main','selection']:
            target=f'local/{name}.o'
            subprocess.run([cxx,*flags,'-c',name+'.cpp','-o',target],cwd=src,check=True)
            objects.append(target)
        lib=llvm/'lib'
        binary=out/'yasa-clang-extractor'
        subprocess.run([cxx,*objects,'-o',binary,'-Wl,-rpath,'+str(lib),
                        lib/'libclang-cpp.so.23.1',lib/'libLLVM.so.23.1'],cwd=src,check=True)
        (out/driver.name).symlink_to(driver)
        for f in (driver,binary):
            shutil.copy2(f,src/'build'/f.name)
        subprocess.run([binary,'--capabilities'],check=True)
        print(edition,'new binary',hashfile(binary),flush=True)
    subprocess.run([sys.executable,'-B',src/'test-metadata.py',src/'build'/binary.name,cc],check=True)

if __name__=='__main__':
    if sys.argv[1:]==['sources']:
        prepare_sources()
    elif sys.argv[1:]==['build']:
        build()
    else:
        raise SystemExit('Use stage.py sources followed by stage.py build')
