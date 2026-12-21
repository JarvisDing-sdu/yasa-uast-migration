"""Verify the fixed-version follow-up separately from the development corpus."""
import argparse
from pathlib import Path

from protocol import (CHECKPOINT, FINAL, MODES, Pack, ROOT, digest, freeze, obj, open_archive,
                      previous, record, run, sig, signature)
from pack_semantics import intermediate, witness
from project import nodes
import bindings
import combinations
import renaming

EXTRA = {
    'combinations': (combinations, '7e871848614894c50e754a1cd06c9700e748e1e53239c0d58ab0a9ed20654c8e',
                     '07520253f7f095683240083fcf52e4b5599227930d1d015204b71f11eb848acd'),
    'bindings': (bindings, 'bf2b00d493d824b5804ce1f702137734f22f8df0fa30186cb1c65a569b9a165d',
                 '6ea9ec3c48d29fbcd502c587f6c730b63b6126975e5ed4de71cda06da185fb6b'),
    'renaming': (renaming, '67c49c406168164158697fa7f8a5e5239a59a1f78bfa122fb89871eddab79366',
                 '5f66817042ccb16207a26a7f29016004fcf754e4dfb15393f0b9960e4ace7b70'),
}


def execute(work, engine, jobs):
    work.mkdir(parents=True, exist_ok=True)
    (work/'final').mkdir()
    code=sig(signature(engine))
    for group,(module,_,_) in EXTRA.items():
        folder=work/group
        freeze(folder,Path('/usr/include/glib-2.0'),Path('recastnavigation'),jobs,module)
        previous.native_programs(folder,module)
        print('frozen',digest(folder/'plan.json'),code,digest(folder/'reference.json'),flush=True)
        output=work/'final'/group
        run(folder,output,engine,MODES,jobs,True,None)
        assert code==sig(signature(engine))
        for mode in MODES:
            assert all(not row['wrong'] for row in obj(output/(mode+'.json')).values()), (group,mode)


def pack(work,output):
    packed=Pack()
    for group,(module,plan_digest,ref_digest) in EXTRA.items():
        inputs=work/group
        assert digest(inputs/'plan.json')==plan_digest and digest(inputs/'reference.json')==ref_digest
        plan=previous.native_programs(inputs,module)
        for name in ['plan.json','reference.json']+[n+'/main.'+item['lang'] for n,item in plan['cases'].items()]:
            packed.add(Path('inputs')/group/name,inputs/name)
        if group=='renaming':
            folder=work/'last'
            assert sig(obj(folder/'worker.json')['engine'])==FINAL
            record(packed,Path('final')/group,folder,plan,group)
            continue
        if group=='combinations':
            runs=[work/'final'/group,work/'fixed']
            intermediate(packed,Path('middle')/group,work/'test1')
        else:
            runs=[work/'bind-probe',work/'bind-corrected']
        for stage,folder,code in zip(['checkpoint','final'],runs,[CHECKPOINT,FINAL],strict=True):
            assert sig(obj(folder/'worker.json')['engine'])==code
            record(packed,Path(stage)/group,folder,plan,group)
            if group=='combinations':
                witness(packed,Path(stage)/group,folder,'leave-inner-3')
    packed.save(output)


def check_cleanup(folder):
    """Match the field, local and generated cleanup by id, even with identical names."""
    unit,=obj(folder/'analysis-manifest.json')['units']
    base=folder/'units'/unit['unitId']
    tree=list(nodes(obj(base/'uast.json')))
    ast={n['id']:n for n in nodes(obj(base/'native/tree.json')) if n.get('kind') and n.get('id')}
    names=[n['_meta'] for n in tree if n.get('type')=='Identifier' and n.get('name')=='log'
           and n.get('_meta',{}).get('clangDeclarationId')]
    def declared(kind):
        return {m['clangDeclarationId'] for m in names if m['clang']['kind']==kind}
    field,=declared('FieldDecl')
    local,=declared('VarDecl')
    assert field!=local and ast[field]['kind']=='FieldDecl' and ast[local]['kind']=='VarDecl'
    assert declared('MemberExpr')=={field} and declared('DeclRefExpr')=={local}
    references=[n['argument']['_meta'] for n in tree if n.get('type')=='ReferenceExpression']
    assert len(references)==2
    for ref in references:
        assert ref['clangDeclarationId']==ast[ref['clang']['id']]['referencedDecl']['id']==local
    receivers=[]
    for n in tree:
        owner=n.get('_meta',{}).get('clangAutomaticDestructor')
        if not owner:
            continue
        callee=n['callee']
        assert owner==callee['object']['_meta']['clangDeclarationId']
        method=ast[callee['property']['_meta']['clangDeclarationId']]
        assert method['kind']=='CXXDestructorDecl' and method['name']=='~Mark'
        assert callee['object']['name']==ast[owner]['name']
        receivers.append(ast[owner]['name'])
    assert sorted(receivers)==['a','b']


def check(bank,measure):
    groups,receipts,seen={},[],set()
    for group,(module,ph,rh) in EXTRA.items():
        inputs=bank/'inputs'/group
        assert digest(inputs/'plan.json')==ph and digest(inputs/'reference.json')==rh
        plan=previous.native_programs(inputs,module)
        if group=='renaming':
            groups[group]=renamed(bank,measure,plan,receipts,seen)
            continue
        stages={s:measure(bank,group,plan,s) for s in ['checkpoint','final']}
        counts=dict(programs=len(plan['cases']),c=0,cpp=0,executions=0,sites=0,
                    partial=0,checkpointWrong=0,finalWrong=0,sameAutoUAST=0)
        for name,item in plan['cases'].items():
            assert item['sha'] not in seen
            seen.add(item['sha'])
            counts[item['lang']]+=1
            counts['executions']+=3*len(item['runs'])
            counts['sites']+=len(item['expected'])
            for stage,results in stages.items():
                row,_,gaps=results['auto',name]
                assert row==results['off',name][0]
                counts[stage+'Wrong']+=len(row['wrong'])
                if stage=='final':
                    counts['partial']+=bool(gaps)
            first,second=stages['checkpoint']['auto',name],stages['final']['auto',name]
            counts['sameAutoUAST']+=first[1][0]==second[1][0]
            for (n,ref),(i,a),(j,b) in zip(item['expected'],first[0]['actual'],second[0]['actual'],strict=True):
                assert n==i==j and ref==b
                receipts.append([group,name,item['lang'],n,ref,a,b])
        assert counts['sameAutoUAST']==counts['programs']
        if group=='combinations':
            for stage in stages:
                check_cleanup(bank/stage/group/'auto/leave-inner-3/observed/report')
            trial=measure(bank,group,plan,'middle')
            for (mode,name),(row,stamp,_) in trial.items():
                original,oldstamp,_=stages['checkpoint'][mode,name]
                assert all(v==[1] for _,v in original['actual'])
                assert all(v is None for _,v in row['actual']) and oldstamp[0]==stamp[0]
            counts['intermediateUnknown']=sum(len(row['wrong']) for (mode,_),(row,_,_) in trial.items() if mode=='auto')
            assert counts['intermediateUnknown']==6
        groups[group]=counts
    assert len(seen)==78 and len(receipts)==264
    return groups,receipts


def renamed(bank,measure,plan,receipts,seen):
    rows=measure(bank,'renaming',plan,'final')
    pairs={}
    counts=dict(programs=len(plan['cases']),c=0,cpp=0,executions=0,sites=0,partial=0,finalWrong=0)
    for name,item in plan['cases'].items():
        assert item['sha'] not in seen
        seen.add(item['sha'])
        counts[item['lang']]+=1
        counts['executions']+=3*len(item['runs'])
        counts['sites']+=len(item['expected'])
        row,_,gaps=rows['auto',name]
        assert row==rows['off',name][0]
        counts['partial']+=bool(gaps)
        counts['finalWrong']+=len(row['wrong'])
        key=name.replace('distinct','same')
        pairs.setdefault(key,[]).append(row['actual'])
        for (n,ref),(i,actual) in zip(item['expected'],row['actual'],strict=True):
            assert n==i
            receipts.append(['renaming',name,item['lang'],n,ref,None,actual])
    assert len(pairs)==12 and all(len(v)==2 for v in pairs.values())
    counts['unchangedPairs']=sum(a==b for a,b in pairs.values())
    return counts


if __name__=='__main__':
    from score import measured
    if not __debug__:
        raise SystemExit('Run with assertions enabled')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run',type=Path,help='empty directory for a fresh, separate run')
    p.add_argument('--engine',type=Path,default=Path('engine'))
    p.add_argument('--jobs',type=int,default=2,choices=range(1,5))
    p.add_argument('--package',type=Path,help='package the original recorded run')
    p.add_argument('--archive',type=Path,default=ROOT/'evidence/combinations.tar.xz')
    a=p.parse_args()
    if a.run:
        execute(a.run.resolve(),a.engine.resolve(),a.jobs)
    else:
        if a.package:
            pack(a.package.resolve(),a.archive)
        print(check(open_archive(a.archive),measured)[0])
