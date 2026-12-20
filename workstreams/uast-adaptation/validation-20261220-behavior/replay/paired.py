"""One frozen source. Observe field identity and integer payload at adjacent sites."""
from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory
from pathlib import Path
import json,os,sys,subprocess,shutil
from reference import job_count,room,digest,save,here,sha,support,standard
from recheck import obj
from compare import run,signature
from numeric import prepare,helper,worker,observer,assess,decode
from paired_cases import cases

def one(folder,name,item):
    lang=item['lang']
    src=folder/name/'src'/('main.'+lang)
    assert item['sha']==digest(src)
    driver=os.environ['CC' if lang=='c' else 'CXX']
    gcc='gcc' if lang=='c' else 'g++'
    runs=[]
    expected=''.join(f'{i} {a}\n{j} {b}\n' for i,a,j,b in item['pairs'])
    with TemporaryDirectory(dir=folder) as tmp:
        extra=Path(tmp)/('support.'+lang)
        shutil.copyfile(folder/'support.c',extra)
        for compiler,opt in ((driver,'-O0'),(driver,'-O2'),(gcc,'-O2')):
            flags=[standard(lang),opt,'-Wall','-Wextra','-pedantic-errors','-Werror']
            subprocess.run([compiler,*flags,str(src),str(extra),'-o','app'],cwd=tmp,timeout=60,check=True)
            answer=subprocess.check_output(['./app'],cwd=tmp,text=True,timeout=10)
            assert answer==expected
            runs.append(dict(compiler=Path(compiler).name,flags=flags,output=answer))
    return name,runs

def init(folder,engine):
    room(folder.parent)
    folder.mkdir()
    (folder/'support.c').write_text(support+helper)
    tickets={}
    for name,lang,text,pairs in cases():
        parent=folder/name/'src'
        parent.mkdir(parents=True)
        src=parent/('main.'+lang)
        src.write_text(text)
        tickets[name]=dict(lang=lang,sha=digest(src),pairs=pairs,sites=[p[0] for p in pairs],
                           expected=''.join(p[1] for p in pairs))
    save(folder/'plan.json',dict(support=digest(folder/'support.c'),generator=digest(here/'paired_cases.py'),
                                  engine=signature(engine),cases=tickets))
    checksum=digest(folder/'plan.json')
    print('Frozen',checksum,len(tickets),sum(len(x['pairs']) for x in tickets.values()),flush=True)
    with ThreadPoolExecutor(max_workers=job_count()) as pool:
        trials=dict(pool.map(lambda kv:one(folder,*kv),tickets.items()))
    assert checksum==digest(folder/'plan.json')
    save(folder/'reference.json',dict(plan=checksum,trials=trials))
    print('Verified',len(trials)*3,'reference runs',flush=True)

def command(base,label,out,source,mode):
    off=['--nativeExtractor','off'] if mode=='off' else []
    return ['node','--import','tsx','src/main.ts','--language','c-cpp',
       '--compileCommands',str(base/'compile_commands.json'),'--astBackend','clang',*off,
       '--sourcePath',str(source.parent),'--buildProfile',str(base/'profile.json'),
       '--ruleConfigFile',str(base/(label+'.json')),'--dumpAllCG','--report',str(out)]

def analyze(suite,engine,copy,out,mode,name,item):
    marker=run(engine,suite,out,name,item)
    base=out/name
    src=suite/name/'src'/('main.'+item['lang'])
    record=dict(expected=[[j,v] for i,k,j,v in item['pairs']])
    stats={}
    for label in ('a','b'):
        dest=base/('seen-'+label)
        trace=base/(label+'.jsonl')
        cmd=command(base,label,dest,src,mode)
        with (base/('seen-'+label+'.log')).open('x') as log:
            result=subprocess.run(cmd,env={**os.environ,'VALUE_TRACE_FILE':str(trace)},cwd=copy,
                                  check=True,timeout=120,stdout=log,stderr=log)
        assert result.returncode==0 and digest(src)==item['sha']
        stats[label]=assess(record,decode(trace),str(src))
    assert stats['a']==stats['b']
    save(base/'numeric.json',stats)
    return dict(**marker,numeric=stats['a'])

def collect(suite,engine,out,mode):
    room(out.parent)
    out.mkdir()
    plan=obj(suite/'plan.json')
    proof=obj(suite/'reference.json')
    assert proof['plan']==digest(suite/'plan.json') and list(plan['cases'])==list(proof['trials'])
    assert signature(engine)==plan['engine'] and mode in ('off','auto')
    os.environ['BEHAVIOR_EXPORT']=mode
    with TemporaryDirectory(dir=out) as tmp:
        copy=Path(tmp)/'engine'
        patch=prepare(engine,copy)
        save(out/'run.json',dict(suite=proof['plan'],requested=mode,selection=list(plan['cases']),**patch))
        save(out/'worker.json',dict(before=(engine/worker).read_text(),after=(copy/worker).read_text()))
        with ThreadPoolExecutor(max_workers=job_count()) as pool:
            rows=list(pool.map(lambda kv:analyze(suite,engine,copy,out,mode,*kv),plan['cases'].items()))
        assert signature(copy)=={**patch['engine'],str(worker):patch['observedWorker']}
        assert digest(copy/observer)==patch['observer'] and signature(engine)==patch['engine']
    save(out/'results.json',rows)
    wrong=[r['case'] for r in rows if r['wrong'] or r['numeric']['wrong'] or r['repeats'] or not r['numeric']['ordered']]
    print(len(rows),'builds',len(wrong),'mismatches',wrong)
    if wrong:raise SystemExit(3)

if __name__=='__main__':
    paths=[Path(x).resolve() for x in sys.argv[2:5]]
    if sys.argv[1]=='freeze':init(*paths)
    elif sys.argv[1]=='run':collect(*paths,sys.argv[5])
    else:raise ValueError(sys.argv[1])
