"""Fresh two-file constructor tests. Each pair varies header layout only."""
from pathlib import Path
from textwrap import dedent
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
from bisect import bisect_right
import sys,os,json,subprocess
from reference import support,native,save,digest,here,job_count,sha,room
from recheck import obj,case_check,summary
from align import nodes,positions
from anchors import check_label
from compare import signature

def examples():
    for shift in (0,6):
        for kind in ('member','macro','default'):
            prefix='\n'*shift
            if kind=='default':
                decl='''struct Cell {
    char *a;
    char *b = a;
    explicit Cell(char *p) :
        a(p) {}
};'''
                fields=[('a',5),('b',3)]
                caller=['Cell x(value_a());','char *y=value_b();','x.a=y;']
                probes=[('x.a','B'),('x.b','A'),('y','B'),('nullptr','_')]
                expected_paths={1:[5,3]}
            else:
                value='ARG(p)' if kind=='macro' else 'p'
                other='ARG(q)' if kind=='macro' else 'q'
                decl='''%s
struct Cell {
    char *a,*b;
    Cell(char *p,char *q) :
        a(%s),
        b(%s) {}
    Cell(const Cell &other) :
        a(other.b),
        b(other.a) {}
};'''%('#define ARG(x) (x)' if kind=='macro' else '// direct operands',value,other)
                fields=[('a',5),('b',6),('a',8),('b',9)]
                caller=['Cell x(value_a(),value_b());','Cell y(x);','x.b=nullptr;']
                probes=[('x.a','A'),('x.b','_'),('y.a','B'),('y.b','A')]
                expected_paths={0:[5],2:[6,8],3:[5,9]}
            main=['#include "cells.hpp"','extern "C" { char *value_a(); char *value_b(); void observe_value(const char *, int); }',
                  'int main(){',*['    '+s for s in caller]]
            sites=list(range(len(main)+1,len(main)+1+len(probes)))
            main+=['    observe_value('+v+',__LINE__);' for v,_ in probes]+['    return 0;','}']
            yield 'header-'+kind+'-'+str(shift)+'-cpp','\n'.join(main)+'\n',prefix+decl+'\n',dict(
                lang='cpp',expected=''.join(v for _,v in probes),sites=sites,
                members=[[f,line+shift] for f,line in fields],
                steps={str(sites[k]):[line+shift for line in seq] for k,seq in expected_paths.items()})

def init(suite):
    room(suite.parent)
    suite.mkdir()
    (suite/'support.c').write_text(support)
    cases={}
    for name,text,header,item in examples():
        folder=suite/name/'src'
        folder.mkdir(parents=True)
        (folder/'main.cpp').write_text(text)
        (folder/'cells.hpp').write_text(header)
        cases[name]=dict(**item,sha=digest(folder/'main.cpp'),header=digest(folder/'cells.hpp'))
    save(suite/'plan.json',dict(support=digest(suite/'support.c'),cases=cases))
    print('frozen',digest(suite/'plan.json'),flush=True)
    proofs={}
    for n,r in cases.items():
        _,proofs[n]=native(suite,n,r)
        folder=suite/n
        unit=folder/'unit.ii'
        args=[os.environ.get('CXX','clang++'),'-std=c++17']
        subprocess.run([*args,'-E',str(folder/'src/main.cpp'),'-o',str(unit)],check=True,timeout=30)
        with (folder/'clang.json').open('xb') as out:
            subprocess.run([*args,'-x','c++-cpp-output','-fsyntax-only','-Xclang','-ast-dump=json',str(unit)],
                check=True,stdout=out,timeout=30)
    save(suite/'reference.json',dict(plan=digest(suite/'plan.json'),proofs=proofs))

if __name__=='__main__':init(Path(sys.argv[1]).resolve())

def clang_members(folder,header):
    offsets,where=positions((folder/'unit.ii').read_bytes())
    tree=obj(folder/'clang.json')
    defaults={x['id']:x['inner'][-1] for x in nodes(tree,True) if x.get('kind')=='FieldDecl' and x.get('hasInClassInitializer')}
    fields=[]
    for n in nodes(tree,True):
        if n.get('kind')!='CXXCtorInitializer':continue
        operand,=n['inner']
        if operand['kind']=='CXXDefaultInitExpr':
            operand=defaults[n['anyInit']['id']]
        offset=operand['range']['begin']['offset']
        i=bisect_right(offsets,offset)-1
        assert i>=0 and where[i][0]==header
        fields.append([n['anyInit']['name'],where[i][1]])
    return fields

def check(p,behavior):
    suite=p/'headers'
    contents=obj(suite/'plan.json')
    expected=obj(suite/'reference.json')
    assert (suite/'support.c').read_text()==support and contents['support']==digest(suite/'support.c')
    assert expected['plan']==digest(suite/'plan.json')
    assert [k for k,*_ in examples()]==list(contents['cases'])==list(expected['proofs'])
    stats={}
    for run,version,mode in [('header9-auto',9,'auto'),('header10-auto',10,'auto'),('header10-off',10,'off')]:
        total=Counter()
        result=[]
        legacy=version==9
        ticket=obj(p/run/'run.json')
        assert ticket['selection']==list(contents['cases']) and ticket['suite']==expected['plan']
        assert ticket['engine']==obj(behavior/f'check{version}-{mode}-dev/run.json')['engine']
        assert ticket['requested']==mode
        for n,main,text,desired in examples():
            f=suite/n
            h=f/'src/cells.hpp'
            assert h.read_text()==text and (f/'src/main.cpp').read_text()==main
            item=contents['cases'][n]
            assert item==dict(**desired,sha=sha(main.encode()),header=sha(text.encode()))
            proof=obj(f/'reference.json')
            assert expected['proofs'][n]==digest(f/'reference.json') and proof['source']==item['sha']
            output=''.join(f'{i} {v}\n' for i,v in zip(item['sites'],item['expected'],strict=True))
            assert [(t['compiler'],t['flags'][:2],t['output']) for t in proof['trials']]==[
                (cc,['-std=c++17',opt],output) for cc,opt in [('clang++','-O0'),('clang++','-O2'),('g++','-O2')]]
            record=case_check(p,run,'headers',n,item,mode)
            assert record['actual']==item['expected'] and not record['repeats']
            result.append(record)
            base=p/run/n
            header=str(Path(obj(base/'compile_commands.json')[0]['directory'])/'cells.hpp')
            assert clang_members(f,header)==item['members']
            total['memberInitializers']+=len(item['members'])
            tree=obj(base/'tree.json')
            fields=[]
            for x in nodes(tree):
                if x.get('type')!='AssignmentExpression':continue
                meta=x.get('_meta',{})
                loc=meta.get('originalLocation',{})
                if loc.get('sourcefile')!=header:continue
                assert meta['clang']['kind']=='CXXCtorInitializer' and meta['originalColumnKnown'] is False
                assert loc['physicalFile']==header
                fields.append([x['left']['property']['name'],loc['start']['line']])
            assert fields==([] if legacy else item['members'])
            total['locatedMembers']+=len(fields)
            seen={}
            for lab in ['a','b']:
                counts,errors=check_label(p,base,'headers',n,item,lab,legacy,{'cells.hpp':h})
                total.update(counts)
                directory=base/lab
                unit,=obj(directory/'analysis-manifest.json')['units']
                tied=obj(directory/'units'/unit['unitId']/'uast.json')
                ids={m['_meta']['nodehash'] for m in nodes(tied) if m.get('type')=='AssignmentExpression' and
                     m.get('_meta',{}).get('clang',{}).get('kind')=='CXXCtorInitializer'}
                for path in obj(directory/'report.sarif')['runs'][0]['results']:
                    route=[z['location']['physicalLocation'] for z in path['codeFlows'][0]['threadFlows'][0]['locations']]
                    source=str(route[-1]['region']['startLine'])
                    selected=[z for z in route if z['nodeHash'] in ids]
                    if selected:
                        assert source not in seen and all(s['artifactLocation']['uri']==header for s in selected)
                        seen[source]=[s['region']['startLine'] for s in selected]
            assert seen==({} if legacy else item['steps'])
        assert result==obj(p/run/'results.json')
        stats[run]=dict(**total,observations=summary(result)['observations'])
    return stats
