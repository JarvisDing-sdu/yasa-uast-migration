"""Keep the post-freeze GArray transfer separate from both development rounds."""
import argparse
from pathlib import Path
from readback import catalog, digest, glib_cases, here, obj, programs, sig, signature
from receipts import release, validated, verify_inputs, worker, summary
from check_values import read_one, dump_cases
from pack import Pack, include_runs, logs
from bundle import open_archive

name_hash='d803aad9bdb280d7aa8f0adbfe9a95d13ca7f0f8253f1ebb27e72bab9f65eb9c'
runs={'glib10':release,'glib11':validated}
headers=[Path('/usr/include/glib-2.0')/filename for filename in ('glib.h','glib/garray.h')]
headers.append(Path('/usr/lib/x86_64-linux-gnu/glib-2.0/include/glibconfig.h'))


def pack_sources(work,out):
    pack=Pack()
    folder=work/'glib'
    plan=verify_inputs(folder,glib_cases)
    assert digest(headers[1])==glib_cases.header
    assert digest(folder/'plan.json')==name_hash
    pack.dump('headers.json',{str(h):digest(h) for h in headers})
    for f in ('plan.json','reference.json','helper.c'):pack.include(work,folder/f)
    for name,item in plan['cases'].items():pack.include(work,folder/name/('main.'+item['lang']))
    for key in runs:
        base=work/key
        for f in ('run.json','auto.json','off.json'):pack.include(work,base/f)
        include_runs(pack,work,base,plan)
    for path in (work/'glib-dumps').rglob('*.json'):
        pack.include(work,path)
    logs(pack,work,'glib-freeze.log','glib10.log','glib11.log','glib-dumps.log','glib-incomplete.log')
    pack.save(out/'transfer.tar.xz')


def score(bank):
    assert digest(bank/'glib/plan.json')==name_hash
    hashes=obj(bank/'headers.json')
    assert set(hashes)==set(map(str,headers)) and hashes[str(headers[1])]==glib_cases.header
    plan=verify_inputs(bank/'glib',glib_cases)
    workers=set()
    for key,code in runs.items():
        workers.add(worker(bank/key,code))
        assert obj(bank/key/'run.json')==dict(plan=name_hash,paired=True,selection=list(plan['cases']),modes=catalog.modes)
    assert len(workers)==1
    cases={}
    rows=[]
    for name,src,item in programs(glib_cases):
        before,after=[read_one(bank,tag,plan,name,item) for tag in runs]
        assert before[1:]==after[1:] and before[1]=={}
        assert len(before[0])==len(after[0])==6
        cases[name]=dict(code=src,diagnostics=after[1],calls=after[2],group='glib',language=item['lang'])
        for i,((site,v),(s0,v0),(s1,v1)) in enumerate(zip(item['expected'],before[0],after[0],strict=True)):
            assert site==s0==s1 and src.splitlines()[site-1].strip()==f'observe_integer(data[{i}],__LINE__);'
            rows.append(dict(group='glib',name=name,language=item['lang'],index=i,line=site,initial=glib_cases.initial[i],
                expected=v,before=v0,after=v1,comparison='r10',r10=v0,before_diagnostics=0,
                after_diagnostics=0,system_initializers=0))
    assert len(cases)==20 and len(rows)==120
    result=summary(rows)
    result['oracle_executions']=len(cases)*3
    result['matched_pairs']=len(cases)*2
    result['languages']={lang:summary([r for r in rows if r['language']==lang]) for lang in ('c','cpp')}
    result['dumps']=dump_cases(bank,bank,'r11',transfer=True)
    return rows,cases,result


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--work',type=Path)
    cli.add_argument('--out',type=Path,default=here.parent/'evidence/r11')
    cli.add_argument('--engine',type=Path,default=Path('engine'))
    args=cli.parse_args()
    if args.work:
        assert sig(signature(args.engine.resolve()))==validated
        pack_sources(args.work.resolve(),args.out.resolve())
    print(score(open_archive(args.out/'transfer.tar.xz'))[2])
