"""Compare the evaluated integer itself with independent native executions.

The observer is installed only in a disposable test copy, with a single worker
import after normal startup. The converter, analyzer, and official CLI remain
byte-identical to the input version. No missing value is imputed.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from concurrent.futures import ThreadPoolExecutor
import os, hashlib, json, sys, subprocess, shutil
from reference import sha, digest, save, load, standard, job_count, room, here
from compare import signature, identifiers

worker=Path('src/interface/c-family-analysis-worker.ts')
observer=Path('src/interface/observe.cjs')
entry="const { execute } = require('./starter')"
hook="require('./observe.cjs')(require('../engine/analyzer/c-family/c-family-analyzer'), Config, process.env.VALUE_TRACE_FILE)"
helper="""#include <stdio.h>
#ifdef __cplusplus
extern "C"
#endif
void observe_integer(int n,int line){printf("%d %d\\n",line,n);}
"""

def prepare(engine,dest):
    assert not dest.exists()
    dest.mkdir()
    for p in ('resource','deps','node_modules','native'):
        (dest/p).symlink_to((engine/p).resolve(strict=True),target_is_directory=True)
    for p in ('tsconfig.json','package.json'):
        shutil.copyfile(engine/p,dest/p)
    shutil.copytree(engine/'src',dest/'src')
    old=(dest/worker).read_text()
    assert old.count(entry)==1 and not (dest/observer).exists()
    (dest/worker).write_text(old.replace(entry,entry+'\n'+hook))
    shutil.copyfile(here/'observe.cjs',dest/observer)
    source=signature(engine)
    actual=signature(dest)
    assert set(actual)==set(source)
    assert [k for k in source if actual[k]!=source[k]]==[str(worker)]
    return dict(engine=source,observedWorker=digest(dest/worker),observer=digest(dest/observer))

def ground(folder,name,record):
    room(folder)
    lang=record['lang']
    src=folder/name/('main.'+lang)
    assert digest(src)==record['sha']
    expected=''.join(f'{i} {v}\n' for i,v in record['expected'])
    trials=[]
    cc,cxx=os.environ.get('CC','clang'),os.environ.get('CXX','clang++')
    with TemporaryDirectory(dir=folder) as tmp:
        extra=Path(tmp)/('output.'+lang)
        shutil.copyfile(folder/'output.c',extra)
        for driver,opt in [(cc if lang=='c' else cxx,opt) for opt in ['-O0','-O2']]+[('gcc' if lang=='c' else 'g++','-O2')]:
            flags=[standard(lang),opt,'-pedantic-errors','-Werror','-Wall','-Wextra']
            subprocess.run([driver,*flags,str(src),str(extra),'-o','program'],cwd=tmp,timeout=40,check=True)
            actual=subprocess.check_output(['./program'],cwd=tmp,text=True,timeout=10)
            assert actual==expected,(name,actual,expected)
            trials.append(dict(compiler=Path(driver).name,flags=flags,output=actual))
    return name,trials

def freeze(folder,group):
    from integer_cases import programs
    room(folder.parent)
    folder.mkdir()
    (folder/'output.c').write_text(helper)
    cases={}
    for name,lang,source,expected in programs(group):
        assert name not in cases and lang in ('c','cpp')
        p=folder/name
        p.mkdir()
        unit=p/('main.'+lang)
        unit.write_text(source)
        assert [i for i,v in expected]==[i for i,l in enumerate(source.splitlines(),1) if l.strip().startswith('observe_integer(')]
        cases[name]=dict(lang=lang,sha=digest(unit),expected=expected)
    save(folder/'plan.json',dict(group=group,cases=cases,support=digest(folder/'output.c'),
           generator=digest(here/'integer_cases.py')))
    print('plan',digest(folder/'plan.json'),len(cases),'builds',sum(len(r['expected']) for r in cases.values()),'readings',flush=True)
    with ThreadPoolExecutor(max_workers=job_count()) as pool:
        trials=dict(pool.map(lambda kv:ground(folder,*kv),cases.items()))
    save(folder/'reference.json',dict(plan=digest(folder/'plan.json'),trials=trials))

def decode(path):
    return [json.loads(row) for row in path.read_text().splitlines()] if path.exists() else []

def assess(item,log,file):
    result=[]
    for entry in log:
        if (entry.get('file')!=file or entry.get('count')!=2 or entry['second']['kind']!='Literal'
            or type(entry['second']['value']) is not int or entry.get('line')!=entry['second']['value']):
            raise ValueError(('observation not located',entry))
        result.append([entry['line'],entry['first']['value']])
    expected=item['expected']
    sites=[n for n,v in expected]
    sequence=[n for n,v in result]
    mismatch=[n for n,v in expected if [w for k,w in result if k==n]!=[v]]
    return dict(expected=expected,actual=result,wrong=mismatch,ordered=sequence==sites,
                unresolved=sum(v is None for _,v in result))

def run_case(suite,engine,output,name,item,mode,assessment=assess):
    room(output)
    work=output/name
    work.mkdir()
    lang=item['lang']
    main=suite/name/('main.'+lang)
    driver='clang' if lang=='c' else 'clang++'
    db=work/'compile_commands.json'
    argv=[driver,standard(lang),'-c',str(main)]
    entry=dict(file=str(main),directory=str(main.parent),arguments=argv)
    save(db,[entry])
    profile=work/'profile.json'
    save(profile,dict(version=1,profileId=name,units=[dict(entryId=identifiers(entry),domainId=name)]))
    rules=work/'rules.json'
    save(rules,[dict(checkerIds=['taint_flow_c_cpp_input'],sources={},sinks={})])
    report=work/'report'
    trace=work/'measure.jsonl'
    options=['--nativeExtractor','off'] if mode=='off' else []
    command=['node','--import','tsx','src/main.ts','--language','c-cpp','--compileCommands',str(db),
        '--astBackend','clang',*options,'--sourcePath',str(main.parent),'--buildProfile',str(profile),
        '--ruleConfigFile',str(rules),'--dumpAllCG','--report',str(report)]
    with (work/'worker.log').open('x') as f:
        proc=subprocess.run(command,cwd=engine,env={**os.environ,'VALUE_TRACE_FILE':str(trace)},stdout=f,stderr=f,timeout=110)
    assert proc.returncode in [0,2],(name,proc.returncode,(work/'worker.log').read_text()[-400:])
    md=load(report/'analysis-manifest.json')
    assert md['language']=='c-cpp' and md['astBackend']=='clang'
    assert md['inputs']==dict(compileCommands=digest(db),buildProfile=digest(profile),ruleConfig=digest(rules))
    assert md['nativeExtractor']==mode and len(md['domains'])==1 and md['domains'][0]['entryPointCount']==1
    u,=md['units']
    assert u['frontend']['actual']==('cli' if mode=='off' else 'native') and u['sourceFile']==str(main)
    assert digest(main)==item['sha']
    row=dict(case=name,frontend=u['frontend']['actual'],status=md['status'],**assessment(item,decode(trace),str(main)))
    save(work/'result.json',row)
    print(name,md['status'],len(row['actual']),row['wrong'],row['ordered'],row['unresolved'],flush=True)
    return row

def run(suite,engine,folder,mode,selection):
    ticket=load(suite/'reference.json')
    assert mode in ('auto','off') and ticket['plan']==digest(suite/'plan.json')
    items=load(suite/'plan.json')['cases']
    assert set(items)==set(ticket['trials'])
    selection=selection or list(items)
    assert len(selection)==len(set(selection)) and set(selection)<=set(items)
    for name in selection:
        record=items[name]
        assert digest(suite/name/('main.'+record['lang']))==record['sha']
        assert [t['output'] for t in ticket['trials'][name]]==[''.join(f'{i} {v}\n' for i,v in record['expected'])]*3
    room(suite)
    folder.mkdir()
    with TemporaryDirectory(dir=folder) as tmp:
        sub=Path(tmp)/'engine'
        patch=prepare(engine,sub)
        save(folder/'run.json',dict(suite=ticket['plan'],requested=mode,selection=selection,**patch))
        save(folder/'worker.json',dict(before=(engine/worker).read_text(),after=(sub/worker).read_text()))
        with ThreadPoolExecutor(max_workers=job_count()) as pool:
            results=list(pool.map(lambda name:run_case(suite,sub,folder,name,items[name],mode),selection))
        assert signature(engine)==patch['engine']
        assert signature(sub)=={**patch['engine'],str(worker):patch['observedWorker']}
        assert digest(sub/observer)==patch['observer']
    save(folder/'results.json',results)
    print(len(results),'builds',sum(len(t['wrong']) for t in results),'bad positions',flush=True)
    if any(t['wrong'] or not t['ordered'] or t['status']!='complete' for t in results):
        raise SystemExit(3)
if __name__=='__main__':
    if sys.argv[1]=='freeze':
        freeze(Path(sys.argv[2]).resolve(),sys.argv[3])
    elif sys.argv[1]=='run':
        run(*(Path(p).resolve() for p in sys.argv[2:5]),sys.argv[5],sys.argv[6:])
    else: raise ValueError(sys.argv[1])
