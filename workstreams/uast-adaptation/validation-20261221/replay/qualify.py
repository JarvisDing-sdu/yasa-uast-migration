"""R13. Can changing just the array reader recover the values without changing the tree?"""
import argparse
import re
from pathlib import Path
from readback import catalog,digest,flags,here,obj,programs,sig,signature
from receipts import (check_invocation, latest, open_archive, readonly, round13, summary, verify_inputs, worker)
from check_values import dump_cases, read_one
from current import panel_hashes
from raster_check import plan_hash
from pack_final import Pack, include_runs, logs, global_constructors

panels={**panel_hashes,'raster':plan_hash,'qualifiers':'a5a6e5c99903b1d99374793f0c69e1078364df40af76a370f2b04d96fd97c24d'}


def archive(work,out):
    pack=Pack()
    for group,(module,old,new) in round13.items():
        src=work/group
        plan=verify_inputs(src,module)
        assert digest(src/'plan.json')==panels[group]
        for f in ('plan.json','reference.json','helper.c'):pack.include(work,src/f)
        for n,item in plan['cases'].items():pack.include(work,src/n/('main.'+item['lang']))
        for tag in ((old,new) if group=='qualifiers' else (new,)):
            base=work/tag
            worker(base,readonly if tag==new else latest)
            for f in ('run.json','auto.json','off.json'):pack.include(work,base/f)
            include_runs(pack,work,base,plan)
            logs(pack,work,tag+'.log')
    pack.dump('system-origin.json',{m:global_constructors(work/'vis13'/m/'mat-element/observed') for m in catalog.modes})
    for path in (work/'trees13').rglob('*.json'):pack.include(work,path)
    logs(pack,work,'qualifiers-freeze.log','trees13.log','test13-pre.log','test13-pre.code','test13-post.log','test13-post.code')
    pack.save(out/'cases.tar.xz')


def score(previous,transfer,final):
    # The converter, native binary, and observer must be identical across this contrast.
    code=obj(final/'s13/worker.json')['engine']
    prior=obj(previous/'s12/worker.json')['engine']
    assert sig(code)==readonly and sig(prior)==latest and set(code)==set(prior)
    assert [k for k in prior if prior[k]!=code[k]]==['src/engine/analyzer/c-family/c/c-analyzer.ts']
    for mode,detail in obj(previous/'system-origin.json').items():
        last=obj(final/'system-origin.json')[mode]
        assert last=={**detail,'declarations':last['declarations']}
    logs=final/'logs'
    for phase,rc,marker in [('pre',1,'1 failing'),('post',0,'2 passing')]:
        assert int((logs/('test13-'+phase+'.code')).read_text())==rc
        assert marker in (logs/('test13-'+phase+'.log')).read_text()
    observed_workers=set()
    rows=[]
    cases={}
    comparisons=0
    for group,(module,old,new) in round13.items():
        left={'raster':transfer,'qualifiers':final}.get(group,previous)
        plan=verify_inputs(final/group,module)
        assert digest(final/group/'plan.json')==panels[group]
        for f in ('plan.json','reference.json','helper.c'):
            assert digest(final/group/f)==digest(left/group/f)
        for bank,tag,code_id in ((left,old,latest),(final,new,readonly)):
            observed_workers.add(worker(bank/tag,code_id))
            assert obj(bank/tag/'run.json')==dict(plan=panels[group],paired=True,selection=list(plan['cases']),modes=catalog.modes)
        for name,src,item in programs(module):
            assert name not in cases
            first,gaps,calls=read_one(left,old,plan,name,item)
            after,g1,c1=read_one(final,new,plan,name,item)
            assert calls==c1 and gaps==g1 and after==item['expected'],(group,name,after)
            if group not in ('raster','qualifiers'):assert first==after
            for mode in catalog.modes:
                # The manifest includes a compiler artifact hash which includes
                # the invocation context. Compare the outputs, not run identities.
                # read_one already bound each manifest to its own inputs and
                # required the complete observed/control fingerprints to agree.
                normalized=[]
                for bank,tag in ((left,old),(final,new)):
                    fp,*_=check_invocation(bank/tag/mode/name,'observed',name,item,mode,flags(item,Path(plan['projectRoot'])))
                    normalized.append(fp[1:])
                assert normalized[0]==normalized[1],(mode,name)
                comparisons+=1
            cases[name]=dict(group=group,language=item['lang'],code=src,diagnostics=gaps,calls=calls)
            initial=list(map(int,re.search(r'data\[\d+\]=\{([0-9,]+)\}',src)[1].split(',')))
            indices=list(map(int,re.findall(r'observe_integer\(data\[(\d+)\]',src)))
            assert len(indices)==len(set(indices))==6
            for pos,(site,v),(s0,v0),(s1,v1) in zip(indices,item['expected'],first,after,strict=True):
                assert s0==s1==site and type(v1) is int
                rows.append(dict(group=group,name=name,language=item['lang'],index=pos,line=site,initial=initial[pos],
                    expected=v,before=v0,after=v1,comparison='r12',before_diagnostics=sum(gaps.values()),
                    after_diagnostics=sum(g1.values()),system_initializers=29 if group=='vision' else 0))
    assert comparisons==304 and len(observed_workers)==1 and len(cases)==152 and len(rows)==912
    results={g:summary([r for r in rows if r['group']==g]) for g in panels}
    results['all']=summary(rows)
    results['languages']={lang:summary([r for r in rows if r['language']==lang]) for lang in ('c','cpp')}
    results['oracle_executions']=len(cases)*3
    results['matched_pairs']=len(cases)*2
    results['equal_uast_callgraph_sarif']=comparisons
    results['dumps']=dump_cases(final,final,'r13')
    assert results['raster']['before']==92 and results['qualifiers']['before']==82
    assert results['all']['before_unresolved']==18 and results['all']['after']==912
    return rows,cases,results


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--work',type=Path)
    cli.add_argument('--out',type=Path,default=here.parent/'evidence/r13')
    cli.add_argument('--engine',type=Path,default=Path('engine'))
    args=cli.parse_args()
    if args.work:
        assert sig(signature(args.engine.resolve()))==readonly
        archive(args.work.resolve(),args.out.resolve())
    before=args.out.parent/'r12'
    r,c,s=score(open_archive(before/'cases.tar.xz'),open_archive(before/'raster.tar.xz'),open_archive(args.out/'cases.tar.xz'))
    print(s['all'])
