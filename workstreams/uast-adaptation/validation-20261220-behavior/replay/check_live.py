"""Reconcile fresh-checkout receipts with archived inputs, including native stdout."""
from collections import Counter
from pathlib import Path
import sys,re
from bundle import Pack
from reference import here,digest
import catalog,live,final
from recheck import obj,sig,groups,numeric_groups

def package(work):
    pack=Pack()
    for name in ['live-sample.json','check-out-all.json','shared.sha']:
        pack.include(work,work/name)
    for name in ['live-sample.log','live-sample-2.log','live-all.log','shared.log']:
        pack.add(name,(work/name).read_bytes().replace(str(here.parents[3]).encode(),b'$ROOT'))
    pack.save(here.parent/'evidence/rerun.tar.xz')

def expected(group,name,files,mode,suites):
    p,seq,grid,paired=suites
    idx=('auto','off').index(mode)
    if group in ('visits','permutations'):
        pair=seq if group=='visits' else grid
        data=pair[1]/('visits10'+mode)/name
        compilers=obj(pair[0]/'timeline/reference.json')['trials'][name]
    elif group=='twins':
        data=paired/('pairs10'+mode)/name
        compilers=obj(paired/'twins/reference.json')['trials'][name]
    else:
        run='header10-'+mode if group=='headers' else final.latest[idx][groups.index(group)]
        data=p/run/name
        if group in ('units',*numeric_groups):
            compilers=obj(p/group/'reference.json')['trials'][name]
        else:
            compilers=obj(p/group/name/'reference.json')['trials']
    record=dict(group=group,case=name,sources={k:digest(v) for k,v in files.items()},compilers=compilers)
    row=obj(data/'result.json')
    if group in (*numeric_groups,'visits','permutations'):
        record.update(values=row['actual'],control=True)
    else:
        steps=0
        for label in 'ab':
            run,=obj(data/label/'report.sarif')['runs']
            for trace in run['results']:
                steps+=len(trace['codeFlows'][0]['threadFlows'][0]['locations'])
        record.update(markers=row['actual'],steps=steps)
        if group=='twins':record.update(values=obj(data/'numeric.json')['a']['actual'],control=True)
    return record

def check_receipt(raw,suites,sample=False):
    root=suites[0]
    worker=obj(root/'ints10auto/run.json')
    assert raw['engine']==sig(worker['engine'])
    assert raw['observer']==worker['observer'] and raw['observedWorker']==worker['observedWorker']
    assert raw['passes'].keys()=={'auto','off'}
    assert raw['passes']['auto']==raw['passes']['off']
    catalogued={(r['group'],r['case']):w for r,w in catalog.library(*suites)}
    if sample:catalogued={k:f for k,f in catalogued.items() if live.sample[k[0]]==k[1]}
    tally=Counter()
    for mode,rows in raw['passes'].items():
        seen=set()
        for x in rows:
            key=(x['group'],x['case'])
            assert key in catalogued and key not in seen
            target=expected(*key,catalogued[key],mode,suites)
            assert sig(x)==sig(target),(mode,key,[k for k in x if x[k]!=target.get(k)])
            tally['runBuilds']+=1
            tally['nativeExecutions']+=len(x['compilers'])
            tally['observedSteps']+=x.get('steps',0)
            tally['controls']+=2 if x['group']=='twins' else int(x.get('control',False))
            seen.add(key)
        assert seen==set(catalogued)
    return dict(builds=len(catalogued),**tally)

def check(root,suites):
    sample=obj(root/'live-sample.json')
    full=obj(root/'check-out-all.json')
    assert sample['tools']==full['tools']
    log=(root/'live-sample.log').read_text()
    assert 'FileNotFoundError' in log and "/clean'" in log
    for name,n in [('live-sample-2.log',11),('live-all.log',303)]:
        lines=(root/name).read_text().splitlines()
        for mode in ('auto','off'):
            assert f'{mode} {n} program builds and {3*n} native executions passed' in lines
    checks=(root/'shared.log').read_text()
    assert re.findall(r'^\s*(\d+) (passing|failing|pending)',checks,re.M)==[('128','passing')]
    files={p:h for h,p in (row.split() for row in (root/'shared.sha').read_text().splitlines())}
    assert len(files)==5 and all(k.startswith('test/') and '..' not in Path(k).parts for k in files)
    return dict(tools=full['tools'],sample=check_receipt(sample,suites,True),all=check_receipt(full,suites),
                sharedPassing=128,sharedFiles=files)

if __name__=='__main__':package(Path(sys.argv[1]).resolve())
