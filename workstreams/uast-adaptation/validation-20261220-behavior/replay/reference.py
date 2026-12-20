"""Freeze small, trusted programs and run them with a separate observation unit."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json, os, re, shutil, subprocess, sys

if not __debug__:
    raise RuntimeError('keep assertions enabled')
here=Path(__file__).resolve().parent
support="""#include <stdio.h>
#ifdef __cplusplus
extern "C" {
#endif
static char a, b;
char *value_a(void) { return &a; }
char *value_b(void) { return &b; }
void observe_value(const char *p, int site) {
    printf("%d %c\\n", site, p == &a ? 'A' : p == &b ? 'B' : p == NULL ? '_' : '?');
}
#ifdef __cplusplus
}
#endif
"""

def sha(b):
    return sha256(b).hexdigest()

def digest(p):
    return sha(p.read_bytes())

def save(dest,value):
    with dest.open('x') as f:
        json.dump(value,f,indent=2,ensure_ascii=False)
        f.write('\n')

def load(src):
    return json.loads(src.read_bytes())

def room(path):
    for p in (path,here):
        if shutil.disk_usage(p).free < (2100 if p==here else 2600)*1024**2:
            raise RuntimeError(f'low space on {p}')

def job_count():
    n=int(os.environ.get('BEHAVIOR_JOBS','3'))
    assert 1 <= n <= 4
    return n

def standard(lang):
    return '-std=c11' if lang=='c' else '-std=c++17'

def freeze(folder,group):
    if group=='development':
        from cases import development
        records=list(development())
    elif group in ('transfer','interactions','holdout'):
        from importlib import import_module
        records=list(getattr(import_module(group),group)())
    else:
        raise ValueError(group)
    assert records and len(records)==len(dict(records))
    folder.mkdir()
    result={}
    for case,(text,sites) in records:
        assert re.fullmatch('[a-z0-9-]+-(c|cpp)',case)
        lang=case.split('-')[-1]
        p=folder/case/'src'
        p.mkdir(parents=True)
        source=p/('main.'+lang)
        source.write_text(text)
        lines=text.splitlines()
        assert list(sites)==[i for i,s in enumerate(lines,1) if s.startswith('    observe_value(')]
        result[case]=dict(sha=digest(source),lang=lang,sites=list(sites),expected=''.join(sites.values()))
    (folder/'support.c').write_text(support)
    scripts=[here/'cases.py',here/'reference.py']
    if group!='development':
        scripts.append(here/(group+'.py'))
    save(folder/'plan.json',dict(group=group,support=digest(folder/'support.c'),cases=result,
                               scripts={f.name:digest(f) for f in scripts}))
    return result

def native(folder,case,record):
    room(folder)
    lang=record['lang']
    source=folder/case/'src'/('main.'+lang)
    assert digest(source)==record['sha']
    cc,cxx=os.environ.get('CC','clang'),os.environ.get('CXX','clang++')
    compilers=[(cc if lang=='c' else cxx,'-O0'),(cc if lang=='c' else cxx,'-O2'),
               ('gcc' if lang=='c' else 'g++','-O2')]
    trials=[]
    expected=list(zip(record['sites'],record['expected'],strict=True))
    with TemporaryDirectory(dir=folder) as tmp:
        for driver,opt in compilers:
            helper=Path(tmp)/('support.'+lang)
            shutil.copyfile(folder/'support.c',helper)
            flags=[standard(lang),opt,'-Wall','-Wextra','-pedantic-errors','-Werror']
            subprocess.run([driver,*flags,str(source),str(helper),'-o','program'],cwd=tmp,check=True,timeout=45)
            events=subprocess.check_output([str(Path(tmp)/'program')],text=True,cwd=tmp,timeout=10)
            actual=[(int(line),value) for line,value in (s.split() for s in events.splitlines())]
            assert actual==expected,(case,actual,expected)
            trials.append(dict(compiler=Path(driver).name,flags=flags,output=events))
    dest=folder/case/'reference.json'
    save(dest,dict(source=record['sha'],trials=trials))
    return case,digest(dest)

def main():
    group,dest=sys.argv[1:]
    folder=Path(dest).resolve()
    room(folder.parent)
    cases=freeze(folder,group)
    print(group, 'plan',digest(folder/'plan.json'),len(cases),'cases',sum(len(r['sites']) for r in cases.values()),'sites',flush=True)
    versions={Path(c).name:subprocess.check_output([c,'--version'],text=True).splitlines()[0]
              for c in (os.environ.get('CC','clang'),os.environ.get('CXX','clang++'),'gcc','g++')}
    with ThreadPoolExecutor(max_workers=job_count()) as pool:
        proofs=dict(pool.map(lambda item:native(folder,*item),cases.items()))
    save(folder/'reference.json',dict(versions=versions,plan=digest(folder/'plan.json'),proofs=proofs))
    print('reference',digest(folder/'reference.json'),flush=True)
if __name__=='__main__':
    main()

