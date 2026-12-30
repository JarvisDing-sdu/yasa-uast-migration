"""Archive and verify ordered-value observations with unmodified worker controls."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json,sys
from bundle import Pack
from control import no_observer,measured
from recheck import sig,obj,unique,read,tree_check
from compare import signature,identifiers
from timeline import generate,assess,generators
from numeric import helper,worker,entry,hook
from reference import here,digest,sha,save,job_count,standard

def series(version):
    assert version in (9,10)
    pair={f'visits{version}{mode}':(mode,f'check{version}-{mode}-dev') for mode in ('auto','off')}
    return ({'visits0':('auto','base'),**pair} if version==9 else pair),tuple(pair)

group='timeline'
def controls(root,engine,version=9):
    runs,observed=series(version)
    out=root/('visit-control' if version==9 else 'visit-control10')
    out.mkdir()
    code=signature(engine)
    save(out/'code.json',code)
    names=[]
    for run in observed:
        assert obj(root/run/'run.json')['engine']==code
        for name,rec in obj(root/group/'plan.json')['cases'].items():
            names.append((run,group,name,rec['lang'],rec['sha']))
    with ThreadPoolExecutor(max_workers=job_count()) as pool:
        list(pool.map(lambda x:no_observer(root,engine,out,x,runs[x[0]][0]=='off'),names))
    assert signature(engine)==code

def pack(root,dest,version=9):
    pack=Pack()
    runs,observed=series(version)
    control='visit-control' if version==9 else 'visit-control10'
    for run in [group,*runs,control]:pack.include(root,root/(run+'.log'))
    for p in (root/group).rglob('*'):
        if p.is_file() and p.suffix in ('.c','.cpp','.json'):pack.include(root,p)
    pack.include(root,root/control/'code.json')
    for run in runs:
        for p in ('run.json','worker.json','results.json'):pack.include(root,root/run/p)
        for name in obj(root/run/'run.json')['selection']:
            for prefix in ['',control] if run in observed else ['']:
                base=root/prefix/run/name
                for file in base.iterdir():
                    if file.is_file() and file.suffix in ('.json','.jsonl'):pack.include(root,file)
                report=base/'report'
                for f in ('callgraph.json','analysis-manifest.json','report.sarif'):
                    pack.include(root,report/f)
                u,=obj(report/'analysis-manifest.json')['units']
                pack.include(root,report/'units'/u['unitId']/'uast.json')
    pack.save(dest)

def check_sources(p,kind='initial'):
    t=p/group
    plan=obj(t/'plan.json')
    proof=obj(t/'reference.json')
    original=generate(plan['group'])
    assert plan['group']==kind and plan['generator']==digest(Path(generators[kind].__file__))
    assert plan['support']==digest(t/'output.c') and (t/'output.c').read_text()==helper
    assert list(original)==list(plan['cases'])==list(proof['trials'])
    assert proof['plan']==digest(t/'plan.json')
    for name,item in plan['cases'].items():
        text=original[name].pop('text')
        file=t/name/('main.'+item['lang'])
        assert file.read_text()==text and item==dict(**original[name],sha=digest(file))
        cc,gcc=('clang','gcc') if item['lang']=='c' else ('clang++','g++')
        rows=proof['trials'][name]
        assert len(rows)==3
        for row,compiler,opt in zip(rows,(cc,cc,gcc),('-O0','-O2','-O2'),strict=True):
            assert row['compiler']==compiler
            assert row['flags']==[standard(item['lang']),opt,'-pedantic-errors','-Werror','-Wall','-Wextra']
            assert row['output']==''.join(f'{n} {v}\n' for n,v in item['expected'])
    return plan['cases']

def check(p,behavior,kind='initial',version=9):
    cases=check_sources(p,kind)
    runs,observed=series(version)
    clean=p/('visit-control' if version==9 else 'visit-control10')
    stat={}
    for run,(mode,original) in runs.items():
        record=obj(p/run/'run.json')
        assert record['suite']==digest(p/group/'plan.json') and record['selection']==list(cases)
        assert record['engine']==obj(behavior/original/'run.json')['engine']
        assert record['requested']==mode
        w=obj(p/run/'worker.json')
        assert w['before'].count(entry)==1 and w['after']==w['before'].replace(entry,entry+'\n'+hook)
        assert sha(w['before'].encode())==record['engine'][str(worker)]
        assert sha(w['after'].encode())==record['observedWorker']
        assert record['observer']==digest(here/'observe.cjs')
        if run in observed:assert obj(clean/'code.json')==record['engine']
        stats=Counter()
        rows=[]
        not_executed={}
        for name,item in cases.items():
            f=p/run/name
            lang=item['lang']
            db=f/'compile_commands.json'
            e,=obj(db)
            src=e['file']
            origin=Path(src)
            folder=origin.parents[2]/run/name
            assert origin.parts[-3:]==(group,name,'main.'+lang)
            assert e['directory']==str(origin.parent)
            assert e['arguments']==['clang' if lang=='c' else 'clang++',standard(lang),'-c',src]
            key=identifiers(e)
            uid=sha(json.dumps([name,name,key],separators=(',',':')).encode())
            profile=f/'profile.json'
            assert obj(profile)==dict(version=1,profileId=name,units=[dict(entryId=key,domainId=name)])
            rules=f/'rules.json'
            assert obj(rules)==[dict(checkerIds=['taint_flow_c_cpp_input'],sources={},sinks={})]
            report=f/'report'
            md=obj(report/'analysis-manifest.json')
            assert md['language']=='c-cpp' and md['astBackend']=='clang' and md['nativeExtractor']==mode
            assert md['inputs']==dict(compileCommands=digest(db),buildProfile=digest(profile),ruleConfig=digest(rules))
            assert not md['diagnostics'] and not md['uncoveredSources'] and not md['unselected']
            domain,=md['domains']
            assert domain['domainId']==md['profileId']==name and domain['entryPointCount']==1
            assert domain['units']==[uid] and domain['status']==md['status']=='complete'
            u,=md['units']
            assert u['unitId']==uid and u['sourceFile']==src and not u['diagnostics']
            driver='native' if mode=='auto' else 'cli'
            assert u['frontend']['actual']==driver and u['frontend']['requested']==mode
            signals=[json.loads(line,object_pairs_hook=unique) for line in read(f/'measure.jsonl').splitlines()]
            row=dict(case=name,frontend=driver,status=md['status'],**assess(item,signals,src))
            assert row==obj(f/'result.json')
            rows.append(row)
            one=measured(report,src,str(folder/'report'))
            graph=one['graph']['domains'][0]['graph']
            seen=[]
            for edge in graph['edges'].values():
                if edge['targetNodeId'].endswith('.observe_integer'):
                    loc=edge['callSite']['loc']
                    assert loc['sourcefile']==src and loc['start']['line']==loc['end']['line']
                    seen.append(loc['start']['line'])
            expected=set(i for i,_ in item['expected'])
            assert expected<=set(seen)<=set(item['sites'].values()) and len(seen)==len(set(seen))
            if set(seen)-expected:not_executed[name]=sorted(set(seen)-expected)
            stats['builds']+=1
            stats['expectedVisits']+=len(item['expected'])
            stats['executedSites']+=len(expected)
            stats['repeatVisits']+=len(item['expected'])-len(expected)
            stats['zeroVisitSites']+=len(item['sites'])-len(expected)
            stats['unknownValues']+=row['unresolved']
            stats['recordedVisits']+=len(row['actual'])
            stats['sequenceMismatchBuilds']+=not row['ordered']
            stats['correctBuilds']+=not row['wrong']
            if run in observed:
                assert row['actual']==item['expected'] and not row['wrong']
                plain=clean/run/name
                request=obj(plain/'request.json')
                end=Path(request['command'][-1])
                assert request['returncode']==0 and end.parts[-3:]==(run,name,'report') and end!=folder/'report'
                off=[] if mode=='auto' else ['--nativeExtractor','off']
                assert request['command']==['node','--import','tsx','src/main.ts','--language','c-cpp',
                       '--compileCommands',str(folder/'compile_commands.json'),'--astBackend','clang',*off,
                       '--sourcePath',str(origin.parent),'--buildProfile',str(folder/'profile.json'),
                       '--ruleConfigFile',str(folder/'rules.json'),'--dumpAllCG','--report',str(end)]
                two=measured(plain/'report',src,str(end))
                assert sig(one)==sig(two)
                stats['controlPairs']+=1
        assert rows==obj(p/run/'results.json')
        stat[run]=dict(**stats,additionalStaticSites=not_executed)
    return stat

if __name__=='__main__':
    root=Path(sys.argv[2]).resolve()
    if sys.argv[1]=='control':
        controls(root,Path(sys.argv[3]).resolve(),int(sys.argv[4]) if len(sys.argv)>4 else 9)
    elif sys.argv[1] in ('pack','grid'):
        version=int(sys.argv[3]) if len(sys.argv)>3 else 9
        kind='permutations' if sys.argv[1]=='grid' else 'visits'
        pack(root,here.parent/'evidence'/(kind+('' if version==9 else '-final')+'.tar.xz'),version)
    else:raise ValueError(sys.argv[1])
