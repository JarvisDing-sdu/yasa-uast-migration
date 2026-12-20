"""Resolve reported locations through the exact node identities of the same run."""
from collections import Counter
from pathlib import Path
import re
from recheck import obj,suite_sources

def nodes(tree):
    stack=[tree]
    while stack:
        n=stack.pop()
        if type(n) is list:stack.extend(n)
        if type(n) is not dict:continue
        if n.get('_meta',{}).get('nodehash'):yield n
        for k,v in n.items():
            if k not in ('_meta','loc') and type(v) in (dict,list):stack.append(v)

def check_label(root,base,group,name,item,label,legacy,extra=None):
    report=base/label
    sources=suite_sources(group,root/group,name,item)
    if extra:sources.update(extra)
    srcdir=Path(obj(base/'compile_commands.json')[0]['directory'])
    text={str(srcdir/k):v.read_text().splitlines() for k,v in sources.items()}
    idx={}
    for u in obj(report/'analysis-manifest.json')['units']:
        tree=obj(report/'units'/u['unitId']/'uast.json')
        for n in nodes(tree):
            meta=n['_meta']
            key=meta['nodehash']
            loc=meta.get('originalLocation') or {}
            facts=(n.get('type'),(n.get('callee') or {}).get('name'),loc.get('sourcefile'),(loc.get('start') or {}).get('line'))
            assert re.fullmatch('[a-f0-9]{32}',key)
            assert idx.setdefault(key,facts)==facts
    domain,=obj(report/'callgraph.json')['domains']
    calls={}
    for edge in domain['graph']['edges'].values():
        func=edge['targetNodeId'].rsplit('.',1)[-1]
        if func not in ('value_a','value_b','observe_value'):continue
        key=edge['callSiteNodehash']
        site=edge['callSite']['loc']
        assert idx[key]==('CallExpression',func,site['sourcefile'],site['start']['line'])
        calls[key]=idx[key]
    counts=Counter()
    issues=[]
    run,=obj(report/'report.sarif')['runs']
    for nr,result in enumerate(run['results']):
        steps=result['codeFlows'][0]['threadFlows'][0]['locations']
        assert len(steps)>=2
        counts['paths']+=1
        for i,s in enumerate(steps):
            loc=s['location']['physicalLocation']
            h=loc['nodeHash']
            kind,callee,file,line=idx[h]
            region=loc['region']
            uri=loc['artifactLocation']['uri']
            row=region['startLine']
            counts['steps']+=1
            target='value_'+label if i==0 else 'observe_value' if i==len(steps)-1 else None
            if target:
                assert h in calls and (kind,callee)==('CallExpression',target),(name,h,kind,callee,target)
                counts['endpoints']+=1
            if legacy and (file,line)==(None,None):
                assert not target and row==0 and kind=='AssignmentExpression' and '/units/' in uri
                issues.append(dict(case=name,label=label,path=nr,offset=i,hash=h,kind=kind))
                counts['unlocated']+=1
                continue
            assert type(row) is int and row>0 and (file,line)==(uri,row),(name,file,line,uri,row)
            assert file in text and row<=len(text[file])
            source=text[file][row-1].strip()
            assert source==region['snippet']['text'].strip(),(name,source,region['snippet'])
            if target:
                assert source.count(target+'(')==1
                if i==0 and 'value_a(' in source and 'value_b(' in source:counts['bothOnOneLine']+=1
            counts['located']+=1
    return counts,issues

def check_cases(root,selection,legacy=True):
    totals=Counter()
    unlocated=[]
    for group,r in selection.items():
        plan=obj(root/group/'plan.json')['cases']
        for name,item in plan.items():
            for label in 'ab':
                counts,issues=check_label(root,root/r/name,group,name,item,label,legacy)
                totals.update(counts)
                unlocated.extend(issues)
    assert totals['steps']==totals['located']+totals['unlocated']
    assert totals['paths']*2==totals['endpoints']
    return dict(**totals,unlocatedSteps=unlocated)

if __name__=='__main__':
    from recheck import groups,auto,cli,baseline
    import sys
    for series in (baseline,auto,cli):
        data=check_cases(Path(sys.argv[1]),dict(zip(groups[:5],series)))
        print(series[0],{k:v for k,v in data.items() if isinstance(v,int)},flush=True)
