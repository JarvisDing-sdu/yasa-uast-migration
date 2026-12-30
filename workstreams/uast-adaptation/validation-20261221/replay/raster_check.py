"""Transfer check after R12. Never promote a read-only control into a changed read."""
import argparse
from pathlib import Path

from readback import catalog, digest, here, obj, programs, raster, sig, signature
from receipts import validated, latest, verify_inputs, worker, summary
from check_values import read_one, dump_cases
from pack import Pack, include_runs, logs
from bundle import open_archive

plan_hash='6a434a2eaeb476f6bc3310b676167883a8522994a83a09fd163ec27d93fe87b5'
runs={'raster11':validated,'raster12':latest}


def archive(work,destination):
    pack=Pack()
    src=work/'raster'
    plan=verify_inputs(src,raster)
    root=Path(plan['projectRoot'])
    assert digest(src/'plan.json')==plan_hash
    assert digest(root/raster.library)==raster.header
    headers=[raster.library,'leptonica/src/alltypes.h','leptonica/src/environ.h',
             'leptonica-build/src/config_auto.h']
    pack.dump('headers.json',{name:digest(root/name) for name in headers})
    for f in ('plan.json','reference.json','helper.c'):pack.include(work,src/f)
    for name,item in plan['cases'].items():pack.include(work,src/name/('main.'+item['lang']))
    for tag,expected in runs.items():
        root=work/tag
        worker(root,expected)
        for f in ('run.json','auto.json','off.json'):pack.include(work,root/f)
        include_runs(pack,work,root,plan)
    for path in (work/'raster-dumps').rglob('*.json'):pack.include(work,path)
    logs(pack,work,'raster-freeze.log','raster11.log','raster12.log','raster-dumps.log')
    pack.save(destination)


def score(bank):
    assert digest(bank/'raster/plan.json')==plan_hash
    assert obj(bank/'headers.json')[raster.library]==raster.header
    plan=verify_inputs(bank/'raster',raster)
    workers=set()
    for key,code in runs.items():
        workers.add(worker(bank/key,code))
        assert obj(bank/key/'run.json')==dict(plan=plan_hash,paired=True,selection=list(plan['cases']),modes=catalog.modes)
    assert len(workers)==1
    cases={}
    rows=[]
    for name,source,item in programs(raster):
        first,last=[read_one(bank,tag,plan,name,item) for tag in runs]
        assert first[1:]==last[1:]
        cases[name]=dict(code=source,diagnostics=last[1],calls=last[2],group='raster',language=item['lang'])
        for i,((site,v),(s0,v0),(s1,v1)) in enumerate(zip(item['expected'],first[0],last[0],strict=True)):
            assert site==s0==s1 and source.splitlines()[site-1].strip()==f'observe_integer(data[{i}],__LINE__);'
            rows.append(dict(group='raster',name=name,language=item['lang'],index=i,line=site,initial=raster.initial[i],
                expected=v,before=v0,after=v1,comparison='r11',before_diagnostics=sum(first[1].values()),
                after_diagnostics=sum(last[1].values()),system_initializers=0))
    assert len(cases)==16 and len(rows)==96
    result=summary(rows)
    result['oracle_executions']=len(cases)*3
    result['matched_pairs']=len(cases)*2
    result['languages']={lang:summary([r for r in rows if r['language']==lang]) for lang in ('c','cpp')}
    result['dumps']=dump_cases(bank,bank,'r12',transfer='raster')
    return rows,cases,result


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--work',type=Path)
    cli.add_argument('--out',type=Path,default=here.parent/'evidence/r12')
    cli.add_argument('--engine',type=Path,default=Path('engine'))
    args=cli.parse_args()
    target=args.out/'raster.tar.xz'
    if args.work:
        assert sig(signature(args.engine.resolve()))==latest
        archive(args.work.resolve(),target)
    print(score(open_archive(target))[2])
