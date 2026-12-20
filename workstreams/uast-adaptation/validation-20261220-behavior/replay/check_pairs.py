"""Score identity and payload jointly. Compare the entire observed and ordinary reports."""
from collections import Counter
from pathlib import Path
import sys,json
from anchors import check_label
from bundle import Pack
from control import measured
from reference import here,standard,digest,support,sha
from recheck import obj,unique,case_check,graph_check,sig
from numeric import entry,hook,worker,helper,assess
from paired_cases import cases

runs=['pairs10auto','pairs10off']
def package(work):
    pack=Pack()
    suite=work/'twins'
    for f in suite.rglob('*'):
        if f.is_file() and f.suffix in ('.c','.cpp','.json'):pack.include(work,f)
    for r in ['twins',*runs]:pack.include(work,work/(r+'.log'))
    for name in runs:
        base=work/name
        for p in ('run.json','worker.json','results.json'):
            pack.include(work,base/p)
        for case in obj(base/'run.json')['selection']:
            d=base/case
            for p in d.iterdir():
                if p.is_file() and p.suffix in ('.jsonl','.json'):pack.include(work,p)
            for label in ('a','b','seen-a','seen-b'):
                report=d/label
                for file in ('analysis-manifest.json','callgraph.json','report.sarif'):pack.include(work,report/file)
                u,=obj(report/'analysis-manifest.json')['units']
                pack.include(work,report/'units'/u['unitId']/'uast.json')
    pack.save(here.parent/'evidence/paired.tar.xz')

def ground(root):
    suite=root/'twins'
    plan=obj(suite/'plan.json')
    trials=obj(suite/'reference.json')
    assert digest(suite/'plan.json')==trials['plan']
    assert plan['generator']==digest(here/'paired_cases.py')
    assert plan['support']==digest(suite/'support.c') and (suite/'support.c').read_text()==support+helper
    assert [name for name,*_ in cases()]==list(plan['cases'])==list(trials['trials'])
    for name,lang,source,pairs in cases():
        src=suite/name/'src'/('main.'+lang)
        assert src.read_text()==source
        assert plan['cases'][name]==dict(lang=lang,pairs=pairs,sha=digest(src),sites=[x[0] for x in pairs],
                                         expected=''.join(x[1] for x in pairs))
        code=source.splitlines()
        for i,_,j,n in pairs:
            assert j==i+1 and 'observe_value(' in code[i-1] and 'observe_integer(' in code[j-1]
            assert code[i-1].split('(')[1].split('.')[0]==code[j-1].split('(')[1].split('.')[0]
            assert type(n) is int
        cc,gcc=('clang','gcc') if lang=='c' else ('clang++','g++')
        expected=''.join(f'{i} {k}\n{j} {v}\n' for i,k,j,v in pairs)
        for t,(compiler,opt) in zip(trials['trials'][name],[(cc,'-O0'),(cc,'-O2'),(gcc,'-O2')],strict=True):
            flags=[standard(lang),opt,'-Wall','-Wextra','-pedantic-errors','-Werror']
            assert t==dict(compiler=compiler,flags=flags,output=expected)
    return plan

def check(root,behavior):
    plan=ground(root)
    results={}
    assert plan['engine']==obj(behavior/'check10-auto-dev/run.json')['engine']
    for run,mode in zip(runs,['auto','off'],strict=True):
        rr=root/run
        ticket=obj(rr/'run.json')
        assert ticket['selection']==list(plan['cases']) and ticket['engine']==plan['engine']
        assert ticket['suite']==digest(root/'twins/plan.json') and ticket['requested']==mode
        w=obj(rr/'worker.json')
        assert w['before'].count(entry)==1 and w['after']==w['before'].replace(entry,entry+'\n'+hook)
        assert sha(w['before'].encode())==ticket['engine'][str(worker)]
        assert sha(w['after'].encode())==ticket['observedWorker']
        assert ticket['observer']==digest(here/'observe.cjs')
        stats=Counter()
        locations=Counter()
        rows=[]
        for name,item in plan['cases'].items():
            marker=case_check(root,run,'twins',name,item,mode)
            case=rr/name
            src=obj(case/'compile_commands.json')[0]['file']
            base=Path(src).parents[3]/run/name
            payload=obj(case/'numeric.json')
            values=[[j,v] for i,k,j,v in item['pairs']]
            for label in ('a','b'):
                counts,issues=check_label(root,case,'twins',name,item,label,False)
                assert not issues
                locations.update(counts)
                clean=measured(case/label,src,str(base/label),expect_paths=True)
                observed=measured(case/('seen-'+label),src,str(base/('seen-'+label)),expect_paths=True)
                assert sig(clean)==sig(observed),(name,label,[k for k in clean if clean[k]!=observed[k]])
                graph_check(clean['graph'],name,src,[j for j,v in values],True)
                events=[json.loads(line,object_pairs_hook=unique) for line in (case/(label+'.jsonl')).read_text().splitlines()]
                for event in events:
                    v=event['first']['value']
                    assert type(event['line']) is int and (v is None or type(v) is int and event['first']['kind']=='Literal')
                assert payload[label]==assess(dict(expected=values),events,src)
                stats['controlPairs']+=1
            assert payload['a']==payload['b']
            record=payload['a']
            rows.append(dict(**marker,numeric=record))
            assert record['ordered'] and not marker['repeats']
            stats['builds']+=1
            stats['selfTransfers']+=name.split('-')[2][0]==name.split('-')[2][1]
            stats['missingValues']+=record['unresolved']
            for expected,identity,(line,value) in zip(item['pairs'],marker['actual'],record['actual'],strict=True):
                _,k,j,v=expected
                assert j==line
                stats['pairs']+=1
                stats['correct']+=k==identity and v==value
                stats['wrongMarker']+=k!=identity
                stats['wrongInteger']+=v!=value
                stats['markedZero']+=v==0 and k!='_'
                stats['unmarkedNonzero']+=v!=0 and k=='_'
                stats['equalValueDifferentIdentity']+=v==73
        assert rows==obj(rr/'results.json')
        results[run]=dict(**stats,locations=dict(locations))
    assert results[runs[0]]==results[runs[1]]
    return results

if __name__=='__main__':package(Path(sys.argv[1]).resolve())
