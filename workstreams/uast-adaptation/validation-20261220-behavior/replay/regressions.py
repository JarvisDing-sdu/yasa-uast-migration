"""Recheck the six end-to-end snippets kept next to the Engine's assertions."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os, sys, subprocess, json
from reference import save, job_count, room, sha, digest, standard
from concurrent.futures import ThreadPoolExecutor

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[1]/'validation-20261220/replay'))
from samples import run, matches, header

names=['index-identity-c','index-identity-cpp','reference-slots','const-readback','result-location','copy-behavior']

def check(case,tests,engine,out):
    room(out)
    c=case.endswith('-c')
    name="index-identity-' + cpp" if case.startswith('index-identity-') else case+"'"
    key="checkValueFlow('"+name+", "+chr(96)
    assert tests.count(key)==1,key
    body=tests.split(key)[1].split(chr(96))[0]+'\n'
    assert '$'+'{' not in body
    events=[s for s in body.splitlines() if 'observe_value(' in s]
    assert events and all(s.endswith(('// marked','// clear')) for s in events)
    marks=''.join('1' if s.endswith('// marked') else '0' for s in events)
    code=header+body
    lang='c' if c else 'cpp'
    with TemporaryDirectory(dir=out) as tmp:
        source=Path(tmp)/('main.'+lang)
        source.write_text(code)
        compiler=os.environ.get('CC' if c else 'CXX','clang' if c else 'clang++')
        native=[]
        for driver,opt in [(compiler,'-O0'),(compiler,'-O2'),('gcc' if c else 'g++','-O2')]:
            flags=[standard(lang),opt,'-Wall','-Wextra','-Werror','-pedantic-errors']
            subprocess.run([driver,*flags,source.name,'-o','program'],cwd=tmp,check=True,timeout=45)
            observed=subprocess.check_output(['./program'],cwd=tmp,text=True,timeout=10)
            assert observed==marks,(case,marks,observed)
            native.append(dict(driver=Path(driver).name,flags=flags,observed=observed))
    result=run(engine,out,case,code,marks)
    result.update(native=native,nativeSha=sha(code.encode()))
    print(case,marks,result['actual'],flush=True)
    return result

if __name__=='__main__':
    engine,output=map(lambda x:Path(x).resolve(),sys.argv[1:3])
    selection=sys.argv[3:] or names
    assert set(selection)<=set(names) and len(set(selection))==len(selection)
    tests=Path(os.environ['ROOT'])/'engine/test/c-family/analyzer/test-clang-engine.ts'
    text=tests.read_text()
    output.mkdir()
    with ThreadPoolExecutor(max_workers=job_count()) as pool:
        rows=list(pool.map(lambda case:check(case,text,engine,output),selection))
    assert text==tests.read_text()
    save(output/'results.json',dict(tests=digest(tests),rows=rows))
    if not all(map(matches,rows)):
        raise SystemExit(3)
