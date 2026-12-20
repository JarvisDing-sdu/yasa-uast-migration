"""Read-only verification of native references, worker identity and measured events."""
from pathlib import Path
import importlib,json
from catalog import cases,first,final,suites,multi,stages,modes,partial,here
from reference import sha,digest,standard
from compare import identifiers
from recheck import obj,sig,unique,tree_check,graph_check
import paths,control,numeric

def validate_inputs(data):
    plans={}
    hashes=set()
    for group,module in suites.items():
        folder=data/group
        plan=obj(folder/'plan.json')
        ref=obj(folder/'reference.json')
        source=here/(module+'.py')
        assert plan['generator']==digest(source) and plan['group']==module
        assert plan['support']==sha(numeric.helper.encode())==digest(folder/'output.c')
        assert ref['plan']==digest(folder/'plan.json')
        script=importlib.import_module(module)
        generated=(script.examples() if group in multi else getattr(script,module)())
        generated=list(generated)
        assert [v[0] for v in generated]==list(plan['cases'])==list(ref['trials'])
        for row in generated:
            if group in multi:
                name,code,answers,runs=row
                lang='cpp'
            else:
                name,lang,code,answers=row
                runs=[[v for _,v in answers]]
            item=plan['cases'][name]
            unit=folder/name/('main.'+lang)
            assert item['sha']==digest(unit)==sha(code.encode())
            assert item['sha'] not in hashes
            hashes.add(item['sha'])
            assert item['lang']==lang and item['expected']==[list(a) for a in answers]
            if group in multi:
                assert item['runs']==runs
                assert [v for i,v in answers]==[sorted(set(t)) for t in zip(*runs,strict=True)]
            sites=[k for k,_ in answers]
            assert sites==[i for i,ln in enumerate(code.splitlines(),1) if ln.strip().startswith('observe_integer(')]
            programs=['clang','clang','gcc'] if lang=='c' else ['clang++','clang++','g++']
            trials=ref['trials'][name]
            assert len(trials)==3*len(runs)
            for i,t in enumerate(trials):
                compiler,scenario=divmod(i,len(runs))
                assert t['compiler']==programs[compiler]
                assert t['flags']==[standard(lang),'-O0' if compiler==0 else '-O2','-pedantic-errors','-Werror','-Wall','-Wextra']
                if group in multi:assert t['argv']==(['one'] if scenario else [])
                assert t['output']==''.join(f'{k} {v}\n' for k,v in zip(sites,runs[scenario],strict=True))
        plans[group]=plan['cases']
    return plans

def check_control(data,run,group,case,item,mode,filename,record):
    pair=data/'final-control'/run/case
    other=obj(pair/'request.json')
    assert other['returncode']==0
    observed=Path(filename).parents[2]/run/case
    report=Path(other['command'][-1])
    assert report.parts[-4:]==('final-control',run,case,'report')
    flags=['--nativeExtractor','off'] if mode=='off' else []
    assert other['command']==['node','--import','tsx','src/main.ts','--language','c-cpp',
        '--compileCommands',str(observed/'compile_commands.json'),'--astBackend','clang',*flags,
        '--sourcePath',str(Path(filename).parent),'--buildProfile',str(observed/'profile.json'),
        '--ruleConfigFile',str(observed/'rules.json'),'--dumpAllCG','--report',str(report)]
    assert record['run']==run and record['case']==case
    for folder,path in [(data/run/case,observed/'report'),(pair,report)]:
        measured=control.measured(folder/'report',filename,str(path))
        assert record['hashes']=={k:sig(v) for k,v in measured.items()}
    graph_check(obj(pair/'report/callgraph.json'),case,filename,[n for n,_ in item['expected']],True)

def check_row(data,run,group,name,item,mode):
    folder=data/run/name
    db=folder/'compile_commands.json'
    rules=folder/'rules.json'
    profile=folder/'profile.json'
    e,=obj(db)
    src=e['file']
    lang=item['lang']
    assert Path(src).parts[-3:]==(group,name,'main.'+lang)
    assert e['directory']==str(Path(src).parent)
    assert e['arguments']==['clang' if lang=='c' else 'clang++',standard(lang),'-c',src]
    entry=identifiers(e)
    uid=sha(json.dumps([name,name,entry],separators=(',',':')).encode())
    assert obj(profile)==dict(version=1,profileId=name,units=[dict(entryId=entry,domainId=name)])
    assert obj(rules)==[dict(checkerIds=['taint_flow_c_cpp_input'],sources={},sinks={})]
    report=folder/'report'
    md=obj(report/'analysis-manifest.json')
    assert md['inputs']==dict(compileCommands=digest(db),buildProfile=digest(profile),ruleConfig=digest(rules))
    assert md['language']=='c-cpp' and md['astBackend']=='clang' and md['nativeExtractor']==mode
    assert not md['uncoveredSources'] and not md['diagnostics'] and not md['unselected']
    domain,=md['domains']
    u,=md['units']
    assert domain['entryPointCount']==1 and domain['status']==md['status'] and domain['units']==[uid]
    assert u['unitId']==uid and u['sourceFile']==src and u['domainId']==name==domain['domainId']==md['profileId']
    assert u['language']==lang
    frontend='native' if mode=='auto' else 'cli'
    assert u['frontend']['actual']==frontend and u['frontend']['requested']==mode
    ast=obj(report/'units'/uid/'uast.json')
    gaps=ast['_meta']['clangBackend']['unsupported']
    tree_check(ast,src,gaps)
    assert ast['_meta']['cFamily']==dict(unitId=uid,profileId=name,sourceFile=src,domainId=name)
    assert md['status']==('partial' if gaps else 'complete')
    assert u['status']==('partial' if gaps else 'analyzed')
    assert u['diagnostics']==[dict(code='clang_conversion_partial',message=f'{k}: {v}') for k,v in gaps.items()]
    graph_check(obj(report/'callgraph.json'),name,src,[k for k,_ in item['expected']],True)
    assert not obj(report/'report.sarif')['runs'][0]['results']
    events=[json.loads(line,object_pairs_hook=unique) for line in (folder/'measure.jsonl').read_bytes().splitlines()]
    assert all(type(e['line']) is int and type(e['count']) is int for e in events)
    if group in multi:
        assert all(type(e['site']) is list and len(e['site'])==1 and type(e['site'][0]) is int for e in events)
        assessment=paths.assess(item,events,src)
    else:
        for event in events:
            value=event['first']['value']
            assert value is None or type(value) is int and event['first']['kind']=='Literal'
        assessment=numeric.assess(item,events,src)
    result=dict(case=name,frontend=frontend,status=md['status'],**assessment)
    assert result==obj(folder/'result.json')
    assert result['ordered']
    return result

def require_final(result,item):
    """Only a complete, exact, ordered reading may pass the last round."""
    assert result['status']=='complete' and result['ordered']
    assert result['actual']==item['expected'] and not result['wrong'] and result['unresolved']==0

def stage_data(dev,export,*,followup=False):
    catalog=validate_inputs(dev)
    assert catalog==validate_inputs(export)
    codes={}
    records={}
    pairs=0
    for stage,run,group in cases():
        if followup:
            if not run.startswith('final-'):
                continue
            stage='r9'
        data=export if run.startswith('final-') else dev
        batch=data/run
        meta=obj(batch/'run.json')
        worker=obj(batch/'worker.json')
        expected=worker['before'].replace(numeric.entry,numeric.entry+'\n'+numeric.hook)
        assert worker['before'].count(numeric.entry)==1 and worker['after']==expected
        assert sha(worker['before'].encode())==meta['engine'][str(numeric.worker)]
        assert sha(expected.encode())==meta['observedWorker']
        observer=here/'observe-set.cjs' if group in multi else numeric.here/'observe.cjs'
        assert meta['observer']==digest(observer)
        assert meta['suite']==digest(data/group/'plan.json')
        assert codes.setdefault(stage,meta['engine'])==meta['engine']
        mode='off' if run.startswith('final-off-') else 'auto'
        assert meta['requested']==mode
        if run not in partial:assert set(meta['selection'])==set(catalog[group])
        assert len(meta['selection'])==len(set(meta['selection'])) and meta['selection']
        control_rows={}
        if data is export:
            assert meta['engine']==obj(export/'final-control/code.json')
            controls=obj(export/'final-control'/(run+'.json'))
            control_rows={c['case']:c for c in controls}
            assert len(controls)==len(control_rows)==len(catalog[group])
        results=[]
        for name in meta['selection']:
            item=catalog[group][name]
            result=check_row(data,run,group,name,item,mode)
            results.append(result)
            if data is export:
                source,=obj(batch/name/'compile_commands.json')
                check_control(data,run,group,name,item,mode,source['file'],control_rows[name])
                require_final(result,item)
                pairs+=1
        assert results==obj(batch/'results.json'),run
        records[run]={r['case']:r for r in results}
    assert len(codes)==len({sig(c) for c in codes.values()})==(1 if followup else len(stages))
    assert pairs==2*sum(len(g) for g in catalog.values())
    for group in suites:
        for name in catalog[group]:
            a,b=(records[final(group,m)][name] for m in modes)
            assert {**a,'frontend':'cli'}==b
            if group=='reserve' and not followup:assert records[first[group]][name]==a
    return catalog,records,codes,pairs
