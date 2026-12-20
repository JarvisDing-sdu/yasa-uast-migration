"""Paired unmodified workers for the integer observer experiment."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from collections import Counter
import json,os,subprocess,sys
from bundle import Pack
from compare import signature
from reference import here,digest,job_count,room,save
from recheck import auto,cli,groups,obj,unique,graph_check,read,sig,tree_check

def no_observer(root,engine,out,item,off=None):
    run,group,name,lang,expected_sha=item
    room(out)
    base=root/run/name
    source=root/group/name/('main.'+lang)
    assert digest(source)==expected_sha
    dest=out/run/name
    dest.mkdir(parents=True)
    report=dest/'report'
    if off is None:off=run in cli
    mode=['--nativeExtractor','off'] if off else []
    cmd=['node','--import','tsx','src/main.ts','--language','c-cpp',
         '--compileCommands',str(base/'compile_commands.json'),'--astBackend','clang',*mode,
         '--sourcePath',str(source.parent),'--buildProfile',str(base/'profile.json'),
         '--ruleConfigFile',str(base/'rules.json'),'--dumpAllCG','--report',str(report)]
    env=dict(os.environ)
    env.pop('VALUE_TRACE_FILE',None)
    with (dest/'run.log').open('x') as fd:
        res=subprocess.run(cmd,cwd=engine,env=env,stdout=fd,stderr=fd,timeout=150)
    save(dest/'request.json',dict(command=cmd,returncode=res.returncode))
    assert res.returncode==0 and digest(source)==expected_sha
    print(run,name,flush=True)

def names(edition):
    assert edition in (9,10)
    return [tuple(run.replace('9',str(edition)) for run in group) for group in [auto,cli]]

def selections(root,edition=9):
    for runs in names(edition):
        for run,group in zip(runs[5:],groups[5:],strict=True):
            for name,item in obj(root/group/'plan.json')['cases'].items():
                yield run,group,name,item['lang'],item['sha']

def collect(root,engine,out,edition=9):
    out.mkdir()
    code=signature(engine)
    current,fallback=names(edition)
    for run in (*current[5:],*fallback[5:]):
        assert code==obj(root/run/'run.json')['engine']
    assert not (engine/'src/interface/observe.cjs').exists()
    save(out/'code.json',code)
    with ThreadPoolExecutor(max_workers=job_count()) as pool:
        list(pool.map(lambda i:no_observer(root,engine,out,i,i[0] in fallback),selections(root,edition)))
    assert signature(engine)==code

def bundle(root,out,dest,edition=9):
    pack=Pack()
    pack.add('code.json',out/'code.json')
    for run,_,name,_,_ in selections(root,edition):
        case=out/run/name
        pack.include(out,case/'request.json')
        report=case/'report'
        for file in ('analysis-manifest.json','callgraph.json','report.sarif'):
            pack.include(out,report/file)
        u,=obj(report/'analysis-manifest.json')['units']
        pack.include(out,report/'units'/u['unitId']/'uast.json')
    pack.save(dest)

def measured(report,src,dest,*,expect_paths=False):
    """Compare identities by a one-to-one renaming across the tree and graph."""
    import re
    md=obj(report/'analysis-manifest.json')
    u,=md['units']
    for k in ('started','finished'):del md[k]
    for k in ('nativeAttemptMs','fallbackMs','totalMs'):
        t=u['frontend'].pop(k,None)
        assert t is None or type(t) in (int,float) and t>=0
    assert u['sourceFile']==src and u['status']=='analyzed' and md['status']=='complete'
    decl,hashes={},{}
    def canonical(x,k=None):
        if isinstance(x,list):return [canonical(v) for v in x]
        if isinstance(x,dict):
            result={}
            for key in sorted(x):
                new=key.replace(dest+'/units/','<report>/units/')
                assert new not in result
                result[new]=canonical(x[key],key)
            return result
        if isinstance(x,str):
            if k in ('nodehash','callSiteNodehash','nodeHash'):
                assert re.fullmatch('[a-f0-9]{32}',x)
                if k!='nodehash':assert x in hashes
                return hashes.setdefault(x,len(hashes))
            if k in ('id','clangDeclarationId','declaration','typeAliasDeclId','clangAutomaticDestructor') and re.fullmatch('0x[0-9a-f]+',x):
                return decl.setdefault(x,len(decl))
            return x.replace(dest+'/units/','<report>/units/')
        return x
    ast=obj(report/'units'/u['unitId']/'uast.json')
    tree_check(ast,src)
    graph=obj(report/'callgraph.json')
    sarif=obj(report/'report.sarif')
    run,=sarif['runs']
    assert bool(run['results'])==expect_paths
    return dict(manifest=md,uast=canonical(ast),graph=canonical(graph),sarif=canonical(sarif))

def check(root,controls,edition=9):
    stats=Counter()
    _,fallback=names(edition)
    code=obj(controls/'code.json')
    for run,group,name,lang,expected_sha in selections(root,edition):
        assert code==obj(root/run/'run.json')['engine']
        case=root/run/name
        other=controls/run/name
        item=obj(root/group/'plan.json')['cases'][name]
        db,=obj(case/'compile_commands.json')
        src=db['file']
        request=obj(other/'request.json')
        initiator=Path(src).parents[2]/run/name
        cmd=request['command']
        end=Path(cmd[-1])
        off=['--nativeExtractor','off'] if run in fallback else []
        assert request['returncode']==0 and end.parts[-3:]==(run,name,'report')
        assert cmd==['node','--import','tsx','src/main.ts','--language','c-cpp',
            '--compileCommands',str(initiator/'compile_commands.json'),'--astBackend','clang',*off,
            '--sourcePath',db['directory'],'--buildProfile',str(initiator/'profile.json'),
            '--ruleConfigFile',str(initiator/'rules.json'),'--dumpAllCG','--report',str(end)]
        assert end!=initiator/'report'
        a=measured(case/'report',src,str(initiator/'report'))
        b=measured(other/'report',src,str(end))
        for k in a:assert sig(a[k])==sig(b[k]),(name,run,k)
        observed=obj(other/'report/callgraph.json')
        graph_check(observed,name,src,[n for n,_ in item['expected']],True)
        stats['pairs']+=1
        stats['cli' if off else 'native']+=1
        stats['observedSites']+=len(item['expected'])
        stats['edges']+=len(observed['domains'][0]['graph']['edges'])
    return dict(stats)

if __name__=='__main__':
    action,*args=sys.argv[1:]
    version=int(args.pop()) if len(args)==4 else 9
    if action=='collect':collect(*map(lambda x:Path(x).resolve(),args),version)
    elif action=='pack':bundle(*map(lambda x:Path(x).resolve(),args),version)
    else: raise ValueError(action)
