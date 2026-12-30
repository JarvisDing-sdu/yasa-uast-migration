"""Per-site sets from two real runs with different argc. Never infer correlation."""
import argparse, json, os, shutil, subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from probes import emit
import numeric
from reference import digest, save, load, job_count, room
from compare import signature

here=Path(__file__).resolve().parent
driver='int &pick(int k,int &x,int &y){return k ? x : y;}'
def examples():
    for form,target,extra,start,probe,alias in [
        ('scalar','pick(argc-1,x,y)',driver,'int x=14,y=16,z=12;','x y z',False),
        ('cell','pick(argc-1,t[0],t[1])',driver,'int t[]={14,16,12};','t[0] t[1] t[2]',False),
        ('field','pick(argc-1,t.x,t.y)','struct Cell { int x,y,z; };\n'+driver,
             'Cell t={14,16,12};','t.x t.y t.z',False),
        ('returned','which(argc-1,t)','int &which(int k,int *t){return k ? t[0] : t[1];}',
             'int t[]={14,16,12};','t[0] t[1] t[2]',False),
        ('tied','pick(argc-1,x,x)',driver,'int x=14,y=16,z=12;','x y z',True),
        ('same-number','pick(argc-1,x,y)',driver,'int x=14,y=14,z=12;','x y z',False),
    ]:
        for live in (False,True):
            use=f'int &r={target};\n    r=37;' if live else f'{target}=37;'
            before=14 if form=='same-number' else 16
            left,right,other=probe.split()
            name,lang,code,_=emit(form+('-saved' if live else '-write'),'cpp',
                f'(void)argv;\n{start}\n{use}\n0 | {left}\n0 | {right}\n0 | {other}',extra)
            code=code.replace('int main(void)','int main(int argc,char **argv)')
            line=[n for n,l in enumerate(code.splitlines(),1) if l.strip().startswith('observe_integer(')]
            assert len(line)==3
            runs=[[37,before,12] if alias else [14,37,12], [37,before,12]]
            yield name,code,[[k,sorted({a,b})] for k,a,b in zip(line,*runs,strict=True)],runs

def ground(folder,name,item):
    src=folder/name/'main.cpp'
    result=[]
    with TemporaryDirectory(dir=folder) as tmp:
        extra=Path(tmp)/'output.cpp'
        shutil.copyfile(folder/'output.c',extra)
        for compiler,opt in [(os.getenv('CXX','clang++'),'-O0'),(os.getenv('CXX','clang++'),'-O2'),('g++','-O2')]:
            flags=['-std=c++17',opt,'-pedantic-errors','-Werror','-Wall','-Wextra']
            subprocess.run([compiler,*flags,str(src),str(extra),'-o','program'],cwd=tmp,timeout=45,check=True)
            for i,args in enumerate(([],['one'])):
                raw=subprocess.check_output(['./program',*args],cwd=tmp,text=True,timeout=10)
                assert raw==''.join(f'{k} {v}\n' for (k,_),v in zip(item['expected'],item['runs'][i],strict=True))
                result.append(dict(compiler=Path(compiler).name,flags=flags,argv=args,output=raw))
    return name,result

def freeze(folder):
    room(folder.parent)
    folder.mkdir()
    (folder/'output.c').write_text(numeric.helper)
    cases={}
    for name,code,expected,runs in examples():
        src=folder/name/'main.cpp'
        src.parent.mkdir()
        src.write_text(code)
        cases[name]=dict(lang='cpp',sha=digest(src),expected=expected,runs=runs)
    save(folder/'plan.json',dict(group='paths',cases=cases,support=digest(folder/'output.c'),
         generator=digest(Path(__file__))))
    print('plan',digest(folder/'plan.json'),len(cases),'programs',flush=True)
    with ThreadPoolExecutor(max_workers=job_count()) as pool:
        trials=dict(pool.map(lambda kv:ground(folder,*kv),cases.items()))
    save(folder/'reference.json',dict(plan=digest(folder/'plan.json'),trials=trials))

def assess(item,log,file):
    actual=[]
    for entry in log:
        assert entry['file']==file and entry['count']==2 and entry['site']==[entry['line']]
        values=entry['values']
        if values is not None:
            assert values and all(type(n) is int for n in values) and sorted(set(values))==values
        actual.append([entry['line'],values])
    expected=item['expected']
    wrong=[k for k,v in expected if [s for n,s in actual if k==n]!=[v]]
    return dict(expected=expected,actual=actual,wrong=wrong,ordered=[k for k,v in expected]==[k for k,v in actual],
                unresolved=sum(v is None for _,v in actual))

def run(folder,engine,out,mode):
    room(folder)
    data=load(folder/'plan.json')
    assert load(folder/'reference.json')['plan']==digest(folder/'plan.json')
    out.mkdir()
    with TemporaryDirectory(dir=out) as tmp:
        copy=Path(tmp)/'engine'
        patch=numeric.prepare(engine,copy)
        shutil.copyfile(here/'observe-set.cjs',copy/numeric.observer)
        patch['observer']=digest(copy/numeric.observer)
        save(out/'run.json',dict(suite=digest(folder/'plan.json'),requested=mode,selection=list(data['cases']),**patch))
        save(out/'worker.json',dict(before=(engine/numeric.worker).read_text(),after=(copy/numeric.worker).read_text()))
        with ThreadPoolExecutor(max_workers=job_count()) as pool:
            rows=list(pool.map(lambda n:numeric.run_case(folder,copy,out,n,data['cases'][n],mode,assess),data['cases']))
        assert signature(engine)==patch['engine']
        assert signature(copy)=={**patch['engine'],str(numeric.worker):patch['observedWorker']}
        assert digest(copy/numeric.observer)==patch['observer']
    save(out/'results.json',rows)
    if any(t['wrong'] or not t['ordered'] or t['status']!='complete' for t in rows):
        raise SystemExit(3)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('suite',type=Path)
    p.add_argument('--freeze',action='store_true')
    p.add_argument('--run',type=Path)
    p.add_argument('--engine',type=Path,default=Path('engine'))
    p.add_argument('--mode',choices=['auto','off'],default='auto')
    a=p.parse_args()
    if a.freeze:freeze(a.suite.resolve())
    if a.run:run(a.suite.resolve(),a.engine.resolve(),a.run.resolve(),a.mode)
    if not (a.freeze or a.run):p.error('use --freeze or --run')
