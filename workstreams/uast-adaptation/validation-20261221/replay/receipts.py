"""Pure checks over the saved, matched runs. Never re-run YASA to compute the scores."""
from collections import Counter
from pathlib import Path
import re
from readback import (aliases12, glib_cases, catalog, command, crossings, digest, flags, graph_check, here, identifiers, numeric,
                      obj, planes, programs, sha, sig, tree_check, fields, boundaries, vision)
from audit import canonicalize, events, location_sites, target_lines
from bundle import open_archive
import experiment
import permutation

frozen={'suite':(planes,'before','after'), 'limits':(crossings,'preLimits','postLimits')}
baseline='2ac1ce9ecc1c6d063a7ed3f3b50ae501c57b05e024dfec946e821fffa01a8e36'
release='312f7400b0f695fc663b1db4d68fab7b43ff283ccbe931bfed65ad749d6ad008'
validated='bf653fe779ccf7cb5145e99057352a2e5eaf9be9925e67be2a2b70ebb902f374'
latest='13c83e2e1fdd0ba4ad2628d91804b602839e8357a27a9324f4cb0938cdfbd338'
readonly='7dd803eb1965110a8ffcbf3bdf7a468281649aba7844e4c0d3f31cb1d2e5bec5'
followup={'suite':(planes,'after','s11'), 'limits':(crossings,'postLimits','l11'),
          'vision':(vision,'vision10','vis11'), 'fields':(fields,'f10','f11'),
          'bounds':(boundaries,'b10','b11')}
recheck={g:(module,r11,r11.removesuffix('11')+'12') for g,(module,_,r11) in followup.items()}
recheck.update(glib=(glib_cases,'glib11','glib12'),aliases=(aliases12,'aliases11','aliases12'))
from readback import raster, qualifiers
round13={group:(module,tag,tag.removesuffix('12')+'13') for group,(module,_,tag) in recheck.items()}
round13.update(raster=(raster,'raster12','raster13'),qualifiers=(qualifiers,'qualifiers12','qualifiers13'))


def verify_inputs(root, generator):
    plan=obj(root/'plan.json')
    ref=obj(root/'reference.json')
    assert ref['plan']==digest(root/'plan.json')
    assert plan['generator']==digest(Path(generator.__file__))
    assert plan['module']==generator.__name__
    assert digest(root/'helper.c')==plan['support']==sha(numeric.helper.encode())
    assert plan['cases']=={n:v for n,_,v in programs(generator)}
    assert list(ref['trials'])==list(plan['cases'])
    for name,code,item in programs(generator):
        assert (root/name/('main.'+item['lang'])).read_text()==code
        trials=ref['trials'][name]
        assert len(trials)==3
        options=flags(item,Path(plan['projectRoot']))
        for attempt,r in enumerate(trials):
            cpp=item['lang']=='cpp'
            driver=(('clang++' if cpp else 'clang') if attempt<2 else ('g++' if cpp else 'gcc'))
            assert r==dict(driver=driver,arguments=[numeric.standard(item['lang']),'-O2' if attempt else '-O0',
                '-Wall','-Wextra','-Werror','-pedantic-errors',*options],
                output=''.join('%d %d\n'%tuple(x) for x in item['expected']))
    return plan


def check_invocation(folder,key,name,item,mode,options,osd=False):
    entry,=obj(folder/'compile_commands.json')
    file=Path(entry['file'])
    assert file.is_absolute() and file.parts[-2:]==(name,'main.'+item['lang'])
    driver='clang' if item['lang']=='c' else 'clang++'
    assert entry==dict(directory=str(file.parent),file=str(file),
        arguments=[driver,numeric.standard(item['lang']),*options,'-c',str(file)])
    assert obj(folder/'profile.json')==dict(version=1,profileId=name,units=[dict(entryId=identifiers(entry),domainId=name)])
    assert obj(folder/'rules.json')==[dict(checkerIds=['taint_flow_c_cpp_input'],sources={},sinks={})]
    result=folder/key
    request=obj(result/'request.json')
    report=result/'report'
    target=Path(request['command'][-1])
    assert target.parts[-4:]==(mode,name,key,'report')
    assert request['command']==command(file,target.parents[1],mode,target)
    md=obj(report/'analysis-manifest.json')
    unit,=md['units']
    domain,=md['domains']
    assert md['inputs']==dict(compileCommands=digest(folder/'compile_commands.json'),
                               buildProfile=digest(folder/'profile.json'),ruleConfig=digest(folder/'rules.json'))
    assert md['language']=='c-cpp' and md['astBackend']=='clang' and md['nativeExtractor']==mode
    assert md['sourcePath']==str(file.parent) and unit['sourceFile']==str(file) and unit['language']==item['lang']
    assert md['profileId']==unit['domainId']==domain['domainId']==name and domain['units']==[unit['unitId']]
    assert domain['entryPointCount']>0 and not md['uncoveredSources'] and not md['unselected'] and not md['diagnostics']
    assert md['started']<=md['finished']
    del md['started'], md['finished']
    frontend=unit['frontend']
    assert frontend['requested']==mode and frontend['actual']==('native' if mode=='auto' else 'cli')
    for field in ('nativeAttemptMs','fallbackMs','totalMs'):
        n=frontend.pop(field,None)
        assert n is None or type(n) in (int,float) and n>=0
    tree=obj(report/'units'/unit['unitId']/'uast.json')
    gaps=tree['_meta']['clangBackend']['unsupported']
    tree_check(tree,str(file),gaps)
    expected=[dict(code='clang_conversion_partial',message=f'{k}: {v}') for k,v in gaps.items()]
    if item.get('installed') == vision.library:
        expected.extend([dict(code='unsupported_cpp_semantics',message='CXXConstructExpr')]*29)
    assert unit['diagnostics']==expected
    assert md['status']==domain['status']==('partial' if expected else 'complete')
    assert unit['status']==('partial' if expected else 'analyzed') and request['returncode']==(2 if expected else 0)
    cg=obj(report/'callgraph.json')
    graph_check(cg,name,str(file),[n for n,_ in item['expected']],True)
    calls=target_lines(cg)
    if item.get('external'):
        assert all(row[1:]==('Imf_3_2::sampleCount','ImfMisc.h',61) for row in calls)
        assert len(calls)==(2 if name in ('exr-two','exr-alias') else 1)
    if osd:
        where=('CombineVertexVertexMasks','__assert_fail',('opensubdiv','sdc','scheme.h'),289,'Literal')
        assert sorted(location_sites(tree))==[(*where,t) for t in ('const char *','unsigned int')]
        assert 'SourceLocExpr' not in gaps
    sarif=obj(report/'report.sarif')
    assert not sarif['runs'][0]['results']
    fingerprint=[sig(md),*map(sig,canonicalize([tree,cg,sarif],target))]
    return fingerprint,str(file),gaps,calls


def check_pair(folder,name,item,mode,options,osd=False):
    observed=check_invocation(folder,'observed',name,item,mode,options,osd)
    plain=check_invocation(folder,'control',name,item,mode,options,osd)
    assert observed==plain,(name,mode,[i for i,(a,b) in enumerate(zip(observed[0],plain[0])) if a!=b])
    assert not (folder/'control/measure.jsonl').exists()
    _,file,gaps,calls=observed
    log=events(folder/'observed')
    assert len(log)==len(item['expected'])
    unknown=0
    for x in log:
        if x['first']['kind']=='Literal':
            assert type(x['first']['value']) is int
        else:
            assert x['first']['value'] is None and x['first']['kind'] in ('BinaryExpression','MemberAccess','UnaryExpression')
            unknown+=1
    result=numeric.assess(item,log,file)
    assert result['ordered'] and result['unresolved']==unknown and result==obj(folder/'observed/result.json')
    return result,gaps,calls


def worker(folder,code):
    meta=obj(folder/'worker.json')
    assert sig(meta['engine'])==code
    assert meta['observer']==digest(numeric.here/'observe.cjs')
    return meta['observedWorker']


def paired_results(bank):
    rows=[]
    previous_worker=None
    for group,(generator,before,after) in frozen.items():
        plan=verify_inputs(bank/group,generator)
        for stage,required in ((before,baseline),(after,release)):
            folder=bank/stage
            actual=worker(folder,required)
            if previous_worker:assert actual==previous_worker
            previous_worker=actual
            assert obj(folder/'run.json')==dict(plan=digest(bank/group/'plan.json'),paired=True,
                selection=list(plan['cases']),modes=catalog.modes)
        for name,code,item in programs(generator):
            initial=[int(s) for s in re.search(r'data\[\d+\]=\{([0-9,]+)\}',code)[1].split(',')]
            idx=[int(k) for k in re.findall(r'observe_integer\(data\[(\d+)\]',code)]
            assert len(idx)==len(set(idx))==len(item['expected'])==6
            parts=[]
            for stage in (before,after):
                both=[]
                for mode in catalog.modes:
                    folder=bank/stage/mode/name
                    result,gaps,calls=check_pair(folder,name,item,mode,flags(item,Path(plan['projectRoot'])))
                    assert result==obj(bank/stage/(mode+'.json'))[name]
                    both.append((result['actual'],gaps,calls))
                assert both[0]==both[1],(name,both)
                parts.append(both[0])
            (first,g0,calls0),(last,g1,calls1)=parts
            assert calls0==calls1 and last==item['expected']
            for k,(line,value),(_,v0),(_,v1) in zip(idx,item['expected'],first,last,strict=True):
                if v0 is None:assert name=='load' and k==1
                assert v0 in (initial[k],value) or (v0 is None and name=='load' and k==1)
                rows.append(dict(group=group,name=name,language=item['lang'],index=k,line=line,
                    initial=initial[k],expected=value,before=v0,after=v1,
                    before_diagnostics=sum(g0.values()),after_diagnostics=sum(g1.values())))
    return rows


def summary(rows):
    changed=[r for r in rows if r['expected']!=r['initial']]
    def right(key,items):
        return sum(r[key]==r['expected'] for r in items)
    counts={'cases':len({r['name'] for r in rows}),'observations':len(rows),
            'before':right('before',rows),'after':right('after',rows),'changes':len(changed),
            'before_unresolved':sum(r['before'] is None for r in rows),
            'before_changed':right('before',changed),'after_changed':right('after',changed)}
    for stage in ('before','after'):
        counts[stage+'_programs']=len({r['name'] for r in rows}-{r['name'] for r in rows if r[stage]!=r['expected']})
        counts[stage+'_zero_diagnostics_wrong']=len({r['name'] for r in rows
                                               if r[stage]!=r['expected'] and not r[stage+'_diagnostics']})
        counts[stage+'_partial']=len({r['name'] for r in rows if r[stage+'_diagnostics']})
    return counts


def header_checks(bank,code_id=release):
    total=0
    for group,module,archive in [('primary',experiment,'r8'),('controls',permutation,'permutation')]:
        folder=bank/group
        origin=open_archive(experiment.here/'evidence'/(archive+'.tar.xz'))/'drivers'
        assert digest(folder/'plan.json')==digest(origin/'plan.json')
        worker(folder,code_id)
        for name,code,item in module.drivers():
            assert (origin/name/'main.cpp').read_text()==code
            both=[check_pair(folder/mode/name,name,item,mode,[],True) for mode in catalog.modes]
            assert both[0]==both[1],(group,name)
            assert both[0][0]['actual']==item['expected'] and sum(both[0][1].values())==125
            total+=len(item['expected'])
    assert total==100
    return total
