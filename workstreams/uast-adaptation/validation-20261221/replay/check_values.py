"""Recompute each row from compiler stdout and both worker reports; require matching sites."""
from collections import Counter
from pathlib import Path
import re
from readback import catalog, digest, obj, flags, sig
from receipts import (check_pair, followup, paired_results, programs, release, summary, validated, latest, recheck,
                      verify_inputs, worker, readonly, round13)
from trees import agree, argv, evidence, identifiers, source, target_entries, check_model

plans={
    'suite':'d7866fb83509a392d7f78d761e10604e87d488c2a44147e501919d6db4d16c8e',
    'limits':'2c33ea541b069f40b987d752075557d26f4f7003630c99cb83d428e8834b88cd',
    'vision':'a82e9ce29be79934aedc93917cadd847c313f88e64f1e35fbac9a8a2979ab6f0',
    'fields':'2f2017556dc239392d85e34c12dd70ea050a0b91e46ae206ca641872b11de40d',
    'bounds':'d85822b4b1bf91f091fda6573518c1df8345a5f26abcf4351cbc69bf07c1c8aa',
}


def origin(bank):
    proof=obj(bank/'system-origin.json')
    assert set(proof)=={'vision10','vis11'}
    rows=None
    for group in proof.values():
        assert set(group)==set(catalog.modes)
        for info in group.values():
            assert all(re.fullmatch('[0-9a-f]{64}',info[k]) for k in ('map','declarations','text'))
            entries=info['rows']
            assert len(entries)==29
            for i,x in enumerate(entries,1):
                assert x['type']==f'const std::_Placeholder<{i}>'
                assert x['kind']=='CXXConstructExpr' and x['globalInitializer'] is True
                assert x['file']=='/usr/include/c++/15/functional' and x['line']==302+i
                assert x['generated']==90493+i and x['offset']>0
            if rows is None:rows=entries
            assert rows==entries
    return dict(sample='mat-element',header=rows[0]['file'],lines=[303,331],global_initializers=len(rows))


def read_one(bank,stage,plan,name,item):
    both=[]
    for mode in catalog.modes:
        root=bank/stage
        result,diagnostics,calls=check_pair(root/mode/name,name,item,mode,flags(item,Path(plan['projectRoot'])))
        assert obj(root/(mode+'.json'))[name]==result
        both.append((result['actual'],diagnostics,calls))
    assert both[0]==both[1], (stage,name)
    return both[0]


def observed(old,new):
    scores=paired_results(old)
    assert len(scores)==216 and summary(scores)['before']==177
    lookup={(r['name'],r['line']):r for r in scores}
    assert len(lookup)==216
    cases={}
    rows=[]
    for group,(module,first,last) in followup.items():
        folder=new/group
        plan=verify_inputs(folder,module)
        assert digest(folder/'plan.json')==plans[group]
        early=group in ('suite','limits')
        prior=old if early else new
        if early:
            for file in ('plan.json','reference.json','helper.c'):
                assert digest(prior/group/file)==digest(folder/file)
        for root,tag,code in [(prior,first,release),(new,last,validated)]:
            assert worker(root/tag,code)==obj(new/'s11/worker.json')['observedWorker']
            assert obj(root/tag/'run.json')==dict(plan=plans[group],paired=True,selection=list(plan['cases']),modes=catalog.modes)
        for name,code,item in programs(module):
            assert name not in cases
            initial=list(map(int,re.search(r'data\[\d+\]=\{([0-9,]+)\}',code)[1].split(',')))
            indices=list(map(int,re.findall(r'observe_integer\(data\[(\d+)\]',code)))
            assert len(indices)==len(set(indices))==len(item['expected'])==6
            before,g0,c0=read_one(prior,first,plan,name,item)
            after,g1,c1=read_one(new,last,plan,name,item)
            assert c0==c1 and g0==g1 and after==item['expected'],(name,before,after)
            if not early:assert not g0
            cases[name]=dict(code=code,diagnostics=g1,calls=c1,group=group,language=item['lang'])
            for i,(site,val),(s0,v0),(s1,v1) in zip(indices,item['expected'],before,after,strict=True):
                assert site==s0==s1 and type(val) is int and type(v1) is int
                if early:
                    prior_row=lookup[name,site]
                    assert prior_row['after']==v0 and prior_row['expected']==v1 and prior_row['index']==i
                a=prior_row['before'] if early else v0
                rows.append(dict(group=group,name=name,language=item['lang'],index=i,line=site,
                    initial=initial[i],expected=val,before=a,after=v1,comparison='r9' if early else 'r10',
                    r10=v0,before_diagnostics=prior_row['before_diagnostics'] if early else sum(g0.values()),
                    after_diagnostics=sum(g1.values()),system_initializers=29 if group=='vision' else 0))
    assert len(cases)==84 and len(rows)==504
    subset=lambda keys:[r for r in rows if r['group'] in keys]
    results={k:summary(subset([k])) for k in followup}
    results['r9_to_r11']=summary(subset(['suite','limits']))
    results['r10_to_r11']=summary(subset(['vision','fields','bounds']))
    results['openexr']=summary([r for r in rows if r['name'].startswith('exr-')])
    for lang in ('c','cpp'):
        group=[r for r in rows if r['language']==lang]
        results[lang]=dict(programs=len({r['name'] for r in group}), sites=len(group),
                           exact=sum(r['after']==r['expected'] for r in group))
    assert results['r9_to_r11']==summary(scores)
    assert results['r10_to_r11']['before']==229
    results['system']=origin(new)
    results['programs']=len(cases)
    results['matched_pairs']=2*len(cases)
    results['oracle_executions']=3*len(cases)
    results['exact']=len(rows)
    results['changed']=sum(r['initial']!=r['expected'] for r in rows)
    results['r10_exact']=sum(r['r10']==r['expected'] for r in rows)
    return rows,cases,results


def dump_cases(bank,archive,version,*,transfer=False):
    assert version in ('r10','r11','r12','r13')
    old=version=='r10'
    out=archive/('cases-out' if old else 'trees'+version[1:])
    registry=recheck if version=='r12' else followup
    if version=='r13':registry={g:round13[g] for g in ('raster','qualifiers')}
    if transfer=='raster':
        assert version=='r12'
        out=archive/'raster-dumps'
        registry={'raster':(None,'raster11','raster12')}
    elif transfer:
        assert version=='r11'
        out=archive/'glib-dumps'
        registry={'glib':(None,'glib10','glib11')}
    code={'r10':release,'r11':validated,'r12':latest,'r13':readonly}[version]
    assert sig(obj(out/'code.json'))==code
    result={}
    for mode in catalog.modes:
        counts=Counter()
        n=0
        for group,(_,previous,final) in registry.items():
            if old and group not in ('suite','limits'):continue
            run=previous if old else final
            for name in obj(bank/group/'plan.json')['cases']:
                target=bank/run/mode/name
                db=target/'compile_commands.json'
                entry,=obj(db)
                uid=identifiers(entry)
                path=Path(entry['file'])
                w=path.parents[2]
                root=w/run/mode/name
                absolute=root/'compile_commands.json'
                dest=out/mode/name
                local=w/out.name/mode/name
                assert obj(dest/'commands.json')==[
                    argv(absolute,mode,path.parent,local/'bulk'),argv(absolute,mode,path,local/(uid+'.json'),uid)]
                report=target/'observed/report'
                unit,=obj(report/'analysis-manifest.json')['units']
                tree=obj(report/'units'/unit['unitId']/'uast.json')
                facts,actual=agree(dest,db,mode,entry,uid,tree['_meta']['clangBackend']['unsupported'])
                assert actual==('native' if mode=='auto' else 'cli')
                assert list(evidence(tree))==facts
                counts.update(k for k,*rest in facts)
                n+=1
        expected = {True:20,'raster':16}.get(transfer,{'r10':36,'r11':84,'r12':120,'r13':32}[version])
        assert n==expected
        result[mode]=dict(pairs=n,annotations=dict(counts))
    assert result['auto']==result['off']
    if old:assert sum(result['auto']['annotations'].values())==114
    return result


def layouts(archive,version):
    folder=archive/('abis' if version=='r10' else 'models'+version[1:])
    assert sig(obj(folder/'code.json'))=={'r10':release,'r11':validated,'r12':latest}[version]
    directory=folder/'targets'
    db=directory/'compile_commands.json'
    for name in ('main.c','main.cpp'):assert (directory/'source'/name).read_text()==source
    src=Path(obj(db)[0]['directory'])
    assert src.parts[-3:]==(folder.name,'targets','source')
    configs=list(target_entries(src))
    assert len(configs)==10 and [r[0] for r in configs]==obj(db)
    for mode in catalog.modes:
        output=directory/mode
        target=src.parent/mode
        absolute=src.parent/'compile_commands.json'
        commands=[argv(absolute,mode,src,target/'bulk')]
        for item,size,unsigned in configs:
            uid=identifiers(item)
            commands.append(argv(absolute,mode,Path(item['file']),target/(uid+'.json'),uid))
            facts,actual=agree(output,db,mode,item,uid,{})
            assert actual==('native' if mode=='auto' else 'cli')
            check_model(facts,item,size,unsigned,with_alias=version=='r12')
        assert obj(output/'commands.json')==commands
    return dict(sources=2,settings=5,entries=len(configs),pairs=2*len(configs))
