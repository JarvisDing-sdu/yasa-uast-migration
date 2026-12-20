"""Run the two independent identity measurements using a frozen suite and one engine."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json, os, subprocess, sys, time
from reference import sha, digest, load, save, room, job_count, standard

def export_mode():
    mode=os.environ.get('BEHAVIOR_EXPORT','auto')
    assert mode in ('auto','off')
    return mode

def frontend_flags():
    return [] if export_mode()=='auto' else ['--nativeExtractor','off']

def actual_frontend():
    return 'native' if export_mode()=='auto' else 'cli'

def signature(engine):
    paths=sorted((engine/'src').rglob('*.ts'))+[engine/'native/clang-extractor/build/yasa-clang-extractor']
    return {str(p.relative_to(engine)):digest(p) for p in paths}

def config(source):
    assert source in ('a','b')
    return [dict(checkerIds=['taint_flow_c_cpp_input'],
       sources=dict(FuncCallReturnValueTaintSource=[dict(fsig='value_'+source,values=['0'],kind='C_INPUT')]),
       sinks=dict(FuncCallTaintSink=[dict(fsig='observe_value',args=['0'],attribute='ValueObservation')]))]

def identifiers(entry):
    values=[entry[k] for k in ['directory','file','arguments']]
    return sha(json.dumps(values,ensure_ascii=False,separators=(',',':')).encode())

def trace(output,file,sites,label,sources):
    """Check the actual reported endpoints against the frozen text on disk."""
    lines=Counter()
    assert label in ('a','b') and file in sources
    assert output['version']=='2.1.0' and len(output['runs'])==1
    def endpoint(step):
        loc=step['location']['physicalLocation']
        path=loc['artifactLocation']['uri']
        region=loc['region']
        n=region['startLine']
        assert path in sources and type(n) is int and 1<=n<=len(sources[path])
        line=sources[path][n-1].strip()
        assert line==region['snippet']['text'].strip()
        return path,n,line
    for run in output['runs']:
        for r in run['results']:
            assert r['entrypoint']['functionName']=='main'
            assert r['sinkInfo']=={'sinkRule':'observe_value','sinkAttribute':['ValueObservation']}
            report,=r['locations']
            loc=report['physicalLocation']
            assert loc['artifactLocation']['uri']==file
            line=loc['region']['startLine']
            assert line in sites,line
            flow,=r['codeFlows']
            thread,=flow['threadFlows']
            steps=thread['locations']
            _,_,start=endpoint(steps[0])
            assert start.count('value_'+label+'(')==1,(label,start)
            end,number,text=endpoint(steps[-1])
            assert (end,number)==(file,line) and text.count('observe_value(')==1
            lines[line]+=1
    return sorted(lines.elements())

def score(record,lines):
    a,b=[set(ls) for ls in lines]
    sites=record['sites']
    assert (a|b)<=set(sites)
    actual=''.join('+' if n in a&b else 'A' if n in a else 'B' if n in b else '_' for n in sites)
    return dict(expected=record['expected'],actual=actual,lines=lines,
                wrong=[n for n,e,o in zip(sites,record['expected'],actual,strict=True) if e!=o],
                repeats=sum(len(ls)-len(set(ls)) for ls in lines))

def run(engine,suite,folder,case,item):
    room(folder)
    work=folder/case
    work.mkdir()
    src=suite/case/'src'
    lang=item['lang']
    source=src/('main.'+lang)
    assert digest(source)==item['sha']
    argv=['clang' if lang=='c' else 'clang++',standard(lang),'-c',str(source)]
    entry=dict(file=str(source),directory=str(src),arguments=argv)
    uid=identifiers(entry)
    db,profile=work/'compile_commands.json',work/'profile.json'
    save(db,[entry])
    save(profile,dict(version=1,profileId=case,units=[dict(entryId=uid,domainId=case)]))
    def invoke(name,arguments):
        cmd=['node','--import','tsx','src/main.ts','--language','c-cpp','--compileCommands',str(db),
             '--astBackend','clang',*frontend_flags(),*map(str,arguments)]
        log=work/(name+'.log')
        with log.open('x') as f:
            p=subprocess.run(cmd,cwd=engine,stdout=f,stderr=f,timeout=120)
        if p.returncode not in ([0] if name=='dump' else [0,2]):
            raise RuntimeError((str(log),p.returncode,log.read_text()[-420:]))
        return p.returncode
    tree=work/'tree.json'
    invoke('dump',['--sourcePath',source,'--dumpAST','--report',tree])
    doc=load(tree)
    meta=doc['_meta']
    assert doc['type']=='CompileUnit' and doc['language']==lang and meta['parseErrors']==[]
    md=meta['compilerDump']
    assert (md['sourceFile'],md['directory'],md['entryId'],md['argv'],md['compilationDatabase'])==(
               str(source),str(src),uid,argv,str(db))
    gaps=meta['clangBackend']['unsupported']
    reports=[]
    for label in ('a','b'):
        rules=work/(label+'.json')
        save(rules,config(label))
        dest=work/label
        ret=invoke(label,['--sourcePath',src,'--buildProfile',profile,'--ruleConfigFile',rules,
                           '--dumpAllCG','--report',dest])
        result=load(dest/'analysis-manifest.json')
        status=result['status']
        assert (ret,status) in [(0,'complete'),(2,'partial')],(case,result)
        assert result['language']=='c-cpp' and result['astBackend']=='clang'
        assert result['inputs']==dict(compileCommands=digest(db),buildProfile=digest(profile),ruleConfig=digest(rules))
        assert not result['uncoveredSources'] and not result['unselected']
        unit,=result['units']
        domain,=result['domains']
        unit_id=sha(json.dumps([case,case,uid],separators=(',',':')).encode())
        assert unit['unitId']==unit_id and unit['domainId']==case and unit['sourceFile']==str(source)
        assert domain['entryPointCount']==1 and domain['units']==[unit_id]
        assert result['nativeExtractor']==md['frontend']['requested']==export_mode()
        assert unit['frontend']['actual']==md['frontend']['actual']==actual_frontend()
        assert unit['status']=='analyzed' and status==('partial' if gaps else 'complete'),(case,unit)
        assert {x['message'] for x in unit['diagnostics']}=={f'{k}: {v}' for k,v in gaps.items()}
        reports.append(trace(load(dest/'report.sarif'),str(source),item['sites'],label,
                             {str(source):source.read_text().splitlines()}))
    assert digest(source)==item['sha']
    row=dict(case=case,sha=item['sha'],frontend=md['frontend']['actual'],gaps=gaps,
             **score(item,reports))
    print(case,row['expected'],row['actual'],len(row['wrong']),row['repeats'],gaps,flush=True)
    save(work/'result.json',row)
    return row

def main():
    src,eng,dest,*selection=sys.argv[1:]
    suite,engine,folder=[Path(p).resolve() for p in (src,eng,dest)]
    receipt=load(suite/'reference.json')
    assert digest(suite/'plan.json')==receipt['plan']
    cases=load(suite/'plan.json')['cases']
    selection=selection or list(cases)
    assert len(set(selection))==len(selection) and set(selection)<=set(cases)
    for case in selection:
        assert receipt['proofs'][case]==digest(suite/case/'reference.json')
    folder.mkdir()
    before=signature(engine)
    save(folder/'run.json',dict(suite=receipt['plan'],engine=before,selection=selection,
                               requested=export_mode(),started=int(time.time())))
    with ThreadPoolExecutor(max_workers=job_count()) as pool:
        rows=list(pool.map(lambda case:run(engine,suite,folder,case,cases[case]),selection))
    assert before==signature(engine)
    save(folder/'results.json',rows)
    print(len(rows),'cases',sum(len(x['wrong']) for x in rows),'wrong,',
          sum(x['repeats'] for x in rows),'repeated,',sum(bool(x['gaps']) for x in rows),'partial')
    if any(x['wrong'] or x['repeats'] or x['gaps'] for x in rows):
        raise SystemExit(3)
if __name__=='__main__':
    main()

