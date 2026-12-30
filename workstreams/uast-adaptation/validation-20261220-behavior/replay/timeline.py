"""Visit order and values. Compare the stream, not a dictionary keyed by location."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from itertools import zip_longest
from tempfile import TemporaryDirectory
import sys,os,json
from bundle import Pack,open_archive
from recheck import obj,read,unique,sig,tree_check
from reference import here,save,sha,digest,job_count,room,standard
from compare import signature,identifiers
from numeric import prepare,helper,ground,run_case,worker,observer,entry,hook
import sequence_cases,permutation_cases

generators={'initial':sequence_cases,'permutations4':permutation_cases}

def generate(group):
    cases={}
    for name,row in getattr(generators[group],group)():
        assert name not in cases and row['expected'] and 'observe_integer' in row['text']
        assert list(row['sites'].values())==[i for i,s in enumerate(row['text'].splitlines(),1)
                                            if s.lstrip().startswith('observe_integer(')]
        cases[name]=row
    return cases

def freeze(folder,group):
    room(folder.parent)
    folder.mkdir()
    (folder/'output.c').write_text(helper)
    cases=generate(group)
    for name,rec in cases.items():
        (folder/name).mkdir()
        path=folder/name/('main.'+rec['lang'])
        path.write_text(rec.pop('text'))
        rec['sha']=digest(path)
    save(folder/'plan.json',dict(group=group,cases=cases,support=digest(folder/'output.c'),
                                 generator=digest(Path(generators[group].__file__))))
    print('plan',digest(folder/'plan.json'),len(cases),'builds',sum(len(r['expected']) for r in cases.values()),'readings',flush=True)
    with ThreadPoolExecutor(max_workers=job_count()) as pool:
        trials=dict(pool.map(lambda kv:ground(folder,*kv),cases.items()))
    save(folder/'reference.json',dict(plan=digest(folder/'plan.json'),trials=trials))

def assess(item,events,source):
    actual=[]
    expected=item['expected']
    for e in events:
        value=e['first']['value']
        assert type(e['line']) is int and e['file']==source and e['count']==2
        assert type(e['second']['value']) is int and e['second']==dict(kind='Literal',value=e['line'])
        assert e['line'] in item['sites'].values()
        assert value is None or type(value) is int and e['first']['kind']=='Literal'
        actual.append([e['line'],value])
    wrong=[i for i,(x,y) in enumerate(zip_longest(expected,actual),1) if x!=y]
    return dict(expected=expected,actual=actual,ordered=[x for x,_ in expected]==[x for x,_ in actual],
                unresolved=sum(v is None for _,v in actual),wrong=wrong)

def collect(suite,engine,dest,mode):
    room(suite)
    items=obj(suite/'plan.json')['cases']
    assert obj(suite/'reference.json')['plan']==digest(suite/'plan.json')
    assert mode in ('auto','off')
    dest.mkdir()
    with TemporaryDirectory(dir=dest) as tmp:
        sub=Path(tmp)/'engine'
        patch=prepare(engine,sub)
        save(dest/'run.json',dict(suite=digest(suite/'plan.json'),requested=mode,selection=list(items),**patch))
        save(dest/'worker.json',dict(before=(engine/worker).read_text(),after=(sub/worker).read_text()))
        with ThreadPoolExecutor(max_workers=job_count()) as pool:
            rows=list(pool.map(lambda n:run_case(suite,sub,dest,n,items[n],mode,assess),items))
        assert signature(engine)==patch['engine'] and digest(sub/observer)==patch['observer']
        assert signature(sub)=={**patch['engine'],str(worker):patch['observedWorker']}
    save(dest/'results.json',rows)
    bad=[r['case'] for r in rows if r['wrong'] or r['status']!='complete']
    print(len(rows),'builds',len(bad),'failures',bad,flush=True)
    if bad:raise SystemExit(3)

if __name__=='__main__':
    if sys.argv[1]=='freeze':freeze(Path(sys.argv[2]).resolve(),sys.argv[3])
    elif sys.argv[1]=='run':collect(*(Path(s).resolve() for s in sys.argv[2:5]),sys.argv[5])
    else:raise ValueError(sys.argv[1])
