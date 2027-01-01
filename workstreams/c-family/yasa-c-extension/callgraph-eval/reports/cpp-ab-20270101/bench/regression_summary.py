"""Independent comparison of the actual test titles, assertions, and mixed SARIF trace positions."""
from pathlib import Path
from collections import Counter
import json
import hashlib
from summary import ROOT,HERE,read,save_csv,digest
regroot=ROOT/'raw/regression'
def mixed(side):
    base,=(regroot/(side+'-mixed-cli')/'tmp').glob('yasa mixed acceptance-*')
    gold=read(base/'gold-frozen.json')
    assert digest(base/'gold-frozen.json')==digest(ROOT/side/'workstreams/c-family/yasa-cpp-extension/fixtures/mixed/gold.json')
    cases={}
    for t in gold['cases']:
        case=t['goldName']
        folder=base/case
        m=read(folder/'report/analysis-manifest.json')
        matched=[]
        record={'expected':t['outcome'],'status':m['status'],'unit_statuses':sorted(u['status'] for u in m['units'])}
        if t['outcome']!='failure':
            assert m['status']=='complete' and all(u['status']=='analyzed' for u in m['units'])
            def loc(l):
                p=l.get('physicalLocation',{})
                return [p.get('artifactLocation',{}).get('uri','').split('/source/')[-1],p.get('region',{}).get('startLine'),p.get('region',{}).get('endLine')]
            sarif=read(folder/'report/report.sarif')
            for run in sarif['runs']:
                for r in run.get('results',[]):
                    matched.append(dict(sink=r.get('sinkInfo'),locations=[loc(l) for l in r['locations']],traces=[[loc(z['location']) for z in tf['locations']] for cf in r.get('codeFlows',[]) for tf in cf['threadFlows']]))
            record['findings']=sorted(matched,key=lambda z:json.dumps(z,sort_keys=True))
            assert bool(matched)==(t['outcome']=='finding')
        else:
            assert m['status']!='complete'
        if case.startswith('c_registers_cpp_callback_'):
            graph=read(folder/'report-clang-graph/callgraph.json')['domains'][0]['graph']
            edges=[]
            for e in graph['edges'].values():
                start=graph['nodes'][e['sourceNodeId']].get('funcDef',{})
                end=graph['nodes'][e['targetNodeId']].get('funcDef',{})
                site=e.get('callSite',{}).get('loc',{})
                if start.get('name')=='c_dispatch' and site.get('start',{}).get('line')==6:
                    edges.append([Path(site['sourcefile']).name,6,start['name'],Path(end['loc']['sourcefile']).name,end['loc']['start']['line'],end['name']])
            assert edges==[['main.c',6,'c_dispatch','callback.cpp',2,'cpp_callback']]
            record['callback_edges']=edges
        cases[case]=record
    return cases
def main():
    suites=['clang-engine','mixed-cli','mixed-regressions','cpp','review-regressions']
    out=[];res={}
    for suite in suites:
        a,b=[regroot/(s+'-'+suite) for s in 'AB']
        hashes=[digest(ROOT/side/f'engine/test/c-family/analyzer/test-{suite}.ts') for side in 'AB']
        assert hashes[0]==hashes[1]
        events=[[json.loads(l) for l in (p/'events.jsonl').read_text().splitlines()] for p in [a,b]]
        d={'test_file_sha256':hashes[0]};res[suite]=d
        for j,(label,p) in enumerate(zip('AB',[a,b])):
            d[label]=read(p/'result.json')['stats']
            d[label]['exit']=int((p/'exit').read_text())
            assert len(events[j])==d[label]['tests'] and len(events[j])>0
        assert [r['title'] for r in events[0]]==[r['title'] for r in events[1]]
        for e,v in zip(*events):
            out.append(dict(suite=suite,title=e['title'],A=e['status'],B=v['status'],equal=e['status']==v['status']))
    save_csv(HERE/'regression.csv',out)
    t={s:mixed(s) for s in 'AB'}
    diff=[k for k in t['A'] if t['A'][k]!=t['B'][k]]
    summary=dict(suites=res,total=len(out),differences=sum(not r['equal'] for r in out),mixed_case_differences=diff,all_passed=all(r['A']==r['B']=='passes' for r in out) and all(res[k][v]['exit']==0 for k in suites for v in 'AB'))
    print(summary)
    (HERE/'regression.json').write_text(json.dumps(summary,indent=2)+'\n')
    (HERE/'mixed-traces.json').write_text(json.dumps(t,indent=2,sort_keys=True)+'\n')
    if diff or not summary['all_passed']:raise SystemExit(1)
if __name__=='__main__': main()
