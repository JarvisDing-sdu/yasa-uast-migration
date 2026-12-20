"""Check the named reference as well as every candidate storage after updates."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import paths, numeric
from probes import emit
from reference import save, job_count, digest, room

def examples():
    for owner,start,target,first,second,untouched,defs in [
        ('names','int a=14,b=16,c=12;', 'choose(argc-1,a,b)','a','b','c',paths.driver.replace('pick','choose')),
        ('array','int a[]={14,16,12};', 'choose(argc-1,a)','a[0]','a[1]','a[2]',
            'int &choose(int k,int *s){return k ? s[0] : s[1];}'),
        ('fields','Cell store={14,16,12};','choose(argc-1,store.x,store.y)','store.x','store.y','store.z',
            'struct Cell {int x,y,z;};\n'+paths.driver.replace('pick','choose')),
    ]:
        for task,body,expected0,expected1 in [
            ('read','r=37;', [37,14,37,12],[37,37,16,12]),
            ('load','', [16,14,16,12],[14,14,16,12]),
            ('replace',f'r=37; {first}=41;', [37,41,37,12],[41,41,16,12]),
            ('alias','int &again=r; again=24;', [24,14,24,12],[24,24,16,12]),
            ('twice','r=37; r=29;', [29,14,29,12],[29,29,16,12]),
        ]:
            name,lang,code,_=emit(f'{owner}-{task}','cpp',
                f'(void)argv;\n{start}\nint &r={target};\n{body}\n0 | r\n0 | {first}\n0 | {second}\n0 | {untouched}',defs)
            code=code.replace('int main(void)','int main(int argc, char **argv)')
            lines=[i for i,line in enumerate(code.splitlines(),1) if line.strip().startswith('observe_integer(')]
            expected=[[i,sorted({a,b})] for i,a,b in zip(lines,expected0,expected1,strict=True)]
            yield name,code,expected,[expected0,expected1]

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
    save(folder/'plan.json',dict(group='aliases',cases=cases,support=digest(folder/'output.c'),
         generator=digest(Path(__file__))))
    print('plan',digest(folder/'plan.json'),len(cases),'programs',flush=True)
    with ThreadPoolExecutor(max_workers=job_count()) as pool:
        trials=dict(pool.map(lambda kv:paths.ground(folder,*kv),cases.items()))
    save(folder/'reference.json',dict(plan=digest(folder/'plan.json'),trials=trials))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('suite',type=Path)
    a=p.parse_args()
    freeze(a.suite.resolve())
