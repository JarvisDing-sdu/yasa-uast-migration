"""Independent checks of the alignment witnesses and legacy one-marker tests."""
from bisect import bisect_right
from pathlib import Path
import re
from reference import sha,digest,here
from recheck import obj,groups,baseline,auto,suite_sources,graph_check
from versions import overlay,versions,tool,recorded
import align

def aligned(root,version=9):
    folder=root/('align'+str(version))
    results=obj(folder/'observations.json')
    assert len(results)==len(align.witnesses)
    for record,w in zip(results,align.witnesses,strict=True):
        g,case,name,line,kind,target,tag=w
        sub=folder/(case+'-'+name)
        assert record==obj(sub/'facts.json')
        assert [record[k] for k in ('case','file','line','kind','type')]==list(w[1:-1])
        group=groups.index(g)
        path=(name+'.tree.json' if g=='units' else 'tree.json')
        before=root/baseline[group]/case/path
        after=root/auto[group].replace('9',str(version))/case/path
        old,current=obj(before),obj(after)
        oldmd,md=[a['_meta']['compilerDump'] for a in (old,current)]
        assert oldmd['entryId']==md['entryId']==record['entryId']
        assert oldmd['argv']==md['argv'] and md['sourceFile']==oldmd['sourceFile']
        compiler=sub/'clang.json'
        raw=sub/('unit.i' if name.endswith('.c') else 'unit.ii')
        src=suite_sources(g,root/g,case,obj(root/g/'plan.json')['cases'][case])[name]
        assert {k:digest(p) for k,p in dict(raw=raw,clang=compiler,src=src,before=before,after=after).items()}==record['sha256']
        offsets,locations=align.positions(raw.read_bytes())
        found=[]
        for node in align.nodes(obj(compiler),True):
            if node.get('kind')!=kind:continue
            begin=node.get('range',{}).get('begin',{}).get('offset')
            if type(begin) is not int:continue
            i=bisect_right(offsets,begin)-1
            if i>=0 and locations[i] and locations[i][:2]==(md['sourceFile'],line):
                found.append((i,node))
        (index,clang),=found
        assert record['expandedLine']==index+1
        assert record['text']==src.read_text().splitlines()[line-1].strip()==locations[index][2]
        assert record['compilerType']==clang.get('type',{}).get('qualType')
        assert record['ctor']==clang.get('ctorType',{}).get('qualType')
        for key,tree in [('before',old),('after',current)]:
            selected=align.match(tree,Path(md['sourceFile']),line,kind,target)
            assert record[key]==align.facts(selected)
            if key=='after':align.validate(clang,selected,tag)
    return dict(total=len(results),changedSelectedFacts=sum(r['before']!=r['after'] for r in results))

def singles(root,version=9):
    prefix="""#include <stdio.h>
static char token;
static char *mark_value(void) { return &token; }
static void observe_value(const char *p) { putchar(p == &token ? '1' : p == NULL ? '0' : '?'); }
"""
    res={}
    prior='older'+str(version)
    for folder,receipt in [(prior+'/actual',prior+'/expected.json'),(prior+'/paired-current',prior+'/paired-reference/results.json'),
                           ('reg'+str(version),None)]:
        path=root/folder
        records=obj(path/'results.json')
        expected=obj(root/receipt) if receipt else None
        rows=records if receipt else records['rows']
        if expected:assert set(expected)=={r['case'] for r in rows}
        for row in rows:
            case=row['case']
            d=path/case
            file='main.c' if case.endswith('-c') else 'main.cpp'
            source=d/'input'/file
            assert digest(source)==row['source']
            text=source.read_text()
            original=prefix+text.split('\n',1)[1]
            if expected:
                proof=expected[case]
                assert sha(original.encode())==proof['sha256']
                assert [row['expected']]*2==proof['compiled']
                assert proof['expected']==row['expected']
            else:
                assert sha(original.encode())==row['nativeSha']
                assert [a['observed'] for a in row['native']]==[row['expected']]*3
            md=obj(d/'tree.json')['_meta']
            assert md['parseErrors']==[] and md['clangBackend']['unsupported']==row['gaps']
            assert md['compilerDump']['frontend']['actual']==row['frontend']=='native'
            filename=md['compilerDump']['sourceFile']
            manifest=obj(d/'results/analysis-manifest.json')
            assert manifest['status']==row['status']==('partial' if row['gaps'] else 'complete')
            assert len(manifest['units'])==1 and manifest['units'][0]['sourceFile']==filename
            sites=[i for i,s in enumerate(text.splitlines(),1) if i>1 and 'observe_value(' in s]
            assert sites==row['observations']
            graph_check(obj(d/'results/callgraph.json'),case,filename,sites,False)
            reported=[]
            for run in obj(d/'results/report.sarif')['runs']:
                for item in run['results']:
                    loc=item['locations'][0]['physicalLocation']
                    assert loc['artifactLocation']['uri']==filename
                    reported.append(loc['region']['startLine'])
            assert sorted(reported)==row['raw'] and len(reported)==len(set(reported))
            assert set(reported)<=set(sites)
            assert ''.join('1' if n in reported else '0' for n in sites)==row['expected']==row['actual']
        res[folder]=dict(builds=len(rows),positions=sum(len(r['expected']) for r in rows),
                         partial={r['case']:r['gaps'] for r in rows if r['gaps']})
    for lang in ('c','cpp'):
        a,b=[(root/prior/'paired-reference'/(k+'-'+lang+'.'+lang)).read_bytes() for k in ('same','other')]
        assert sum(x!=y for x,y in zip(a,b,strict=True))==1
    assert sum(a['positions'] for a in res.values())==276
    return res

def checks(root):
    version=obj(root/'versions.json')
    assert version['extractor']==recorded
    for i in versions:assert digest(root/overlay(i))==version['versions'][str(i)]['patch']
    assert digest(root/'changes.patch')==version['increment']
    for g in groups:
        plan=obj(root/g/'plan.json')
        for name,h in plan.get('scripts',{}).items():
            assert '/' not in name and name.endswith('.py')
            file=root/'reference-v1.py' if g in ('dev','move') and name=='reference.py' else here/name
            assert h==digest(file)
        if 'fixtures' in plan:assert plan['fixtures']==digest(here/'units.py')
        if 'generator' in plan:
            assert plan['generator']==digest(root/'integer_cases-v1.py' if g=='numbers' else here/'integer_cases.py')
    totals={}
    for suite in ('be-parser9','be-analyzer9'):
        body=(root/'tests'/(suite+'.log')).read_text()
        count,=re.findall(r'^\s*(\d+) passing',body,re.M)
        assert not re.search(r'^\s*\d+ (?:pending|failing)',body,re.M)
        totals[suite]=int(count)
    assert (root/'tests/be-ref9.log').read_text()==''
    return dict(alignment=aligned(root),historical=singles(root),tests=totals)

if __name__=='__main__':
    from bundle import open_archive
    print(checks(open_archive(here.parent/'evidence/behavior.tar.xz')))
