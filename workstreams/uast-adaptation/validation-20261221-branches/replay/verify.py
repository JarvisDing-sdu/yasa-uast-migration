"""Re-score value sets from archived records without executing any project or test."""
import argparse
from collections import Counter
import csv
from io import StringIO
import json
from pathlib import Path

from importlib.util import module_from_spec, spec_from_file_location
from freeze import (HERE, conditions, digest, guards, numeric, obj, resample, sig,
                    signature, thresholds, variation, writes)
from bundle import open_archive
from paths import assess
from project import nodes
from readback import sha
from receipts import check_invocation, readonly, round13, verify_inputs
from run import checked_observer

# Historical replay tools also have an unrelated transfer.py.
spec = spec_from_file_location('transfer', HERE/'transfer.py')
transfer = module_from_spec(spec)
spec.loader.exec_module(transfer)

GROUPS = dict(first=conditions, writes=writes, guards=guards, thresholds=thresholds,
              transfer=transfer, variation=variation, resample=resample)
MODES = ['auto', 'off']
REPLACED = {'unrelated-c','unrelated-cpp'}
FINAL = '80f418c351c36aa7713a1aa82475798356adc1259d0a0224d4146d1e1151adfe'
VERSIONS = dict(before=readonly, initial='c8837e8de74bbdc9894bbc5f9a6d288d475db44da1e710091364ed6cf31dacd3',
                second='43c109b13641f7dc371749c71b990ea8d1f70e48a2e2a8426e1e7cea72236cb1', final=FINAL)


def native_programs(folder, module):
    plan, ref = obj(folder/'plan.json'),obj(folder/'reference.json')
    assert ref['plan']==digest(folder/'plan.json') and plan['group']==module.__name__
    assert plan['generator']==digest(Path(module.__file__)) and plan['support']==digest(numeric.here/'numeric.py')
    assert list(ref['trials'])==list(plan['cases'])==[n for n,_ in module.examples()]
    if module is transfer:
        assert plan['engine']==VERSIONS['initial']
    for name,spec in module.examples():
        item=plan['cases'][name]
        content, locations=spec.build()
        assert item['lang']==spec.lang and item['header']==spec.header
        assert content==(folder/name/('main.'+spec.lang)).read_text()
        assert sha(content.encode())==item['sha'] and locations==item['expected']
        assert item['runs']==list(map(list,spec.runs))
        # Each input must have a complete, ordered trace from all three builds.
        trials=[]
        for driver,opt in [('clang','-O0'),('clang','-O2'),('gcc','-O2')]:
            if spec.lang=='cpp':
                driver='clang++' if driver=='clang' else 'g++'
            flags=[numeric.standard(spec.lang),opt,'-Wall','-Wextra','-Werror','-pedantic-errors',*item['options']]
            for index,execution in enumerate(spec.runs):
                output=''.join(f'{line} {value}\n' for (line,_),value in zip(locations,execution,strict=True))
                trials.append(dict(driver=driver,flags=flags,args=['different']*index,output=output))
        assert ref['trials'][name]==trials
        measured=[dict(tuple(map(int,s.split())) for s in t['output'].splitlines()) for t in trials]
        assert [[n,sorted({m[n] for m in measured})] for n,_ in locations]==locations
    return plan


def mapping(case):
    unit,=obj(case/'report/analysis-manifest.json')['units']
    path=case/'report/units'/unit['unitId']
    raw={n['id']:n for n in nodes(obj(path/'native/tree.json')) if n.get('kind') and n.get('id')}
    tree=obj(path/'uast.json')
    result=[]
    for expr in nodes(tree):
        if expr.get('type')!='ConditionalExpression':
            continue
        conditional=raw[expr['_meta']['clang']['id']]
        test=expr['test']
        source=raw[test['_meta']['clang']['id']]
        assert conditional['kind']=='ConditionalOperator' and conditional['inner'][0]['id']==source['id']
        assert source['kind']=='BinaryOperator' and source['opcode']==test['operator']
        pair=[]
        for side,operand in zip(('left','right'),source['inner'],strict=True):
            ref,=[e['referencedDecl'] for e in nodes(operand) if e.get('kind')=='DeclRefExpr']
            assert ref['id']==test[side]['_meta']['clangDeclarationId']
            assert ref['name']==test[side]['name']
            pair.append(ref['name'])
        result.append(pair[0]+test['operator']+pair[1])
    assert result==['x<low','x>high']


def read_group(bank, group, plan, stage):
    folder=bank/stage/group
    worker=obj(folder/'worker.json')
    assert sig(worker['engine'])==VERSIONS[stage]
    assert worker['observer']==sha(checked_observer().encode())
    assert worker['observedWorker']!=worker['engine'][str(numeric.worker)]
    assert obj(folder/'run.json')==dict(plan=digest(bank/'inputs'/group/'plan.json'),modes=MODES,
                                       paired=True,selection=list(plan['cases']))
    measured={}
    for mode in MODES:
        scores=obj(folder/(mode+'.json'))
        assert set(scores)==set(plan['cases'])
        for name,item in plan['cases'].items():
            path=folder/mode/name
            observed, plain = [check_invocation(path,key,name,item,mode,item['options'])
                               for key in ('observed','control')]
            assert observed==plain and not (path/'control/measure.jsonl').exists()
            fingerprint,file,gaps,_=observed
            result=assess(item,numeric.decode(path/'observed/measure.jsonl'),file)
            assert result['ordered'] and result==obj(path/'observed/result.json')==scores[name]
            if mode=='auto' and name in ('bounds-in-c','bounds-in-cpp'):
                mapping(path/'observed')
            measured[mode,name]=(result,fingerprint[1:],gaps)
    return measured


def paired(bank):
    counts, corrections, stages, records = {}, {}, {}, []
    seen=set()
    for group,module in GROUPS.items():
        folder=bank/'inputs'/group
        plan=native_programs(folder,module)
        versions=['before','final']
        if group=='transfer':versions.insert(1,'initial')
        if group=='variation':versions.insert(1,'second')
        data={stage:read_group(bank,group,plan,stage) for stage in versions}
        total=Counter()
        for name,item in plan['cases'].items():
            for stage in versions:
                assert data[stage]['auto',name][0]==data[stage]['off',name][0]
                for mode in MODES:
                    # The manifest contains the runtime version. Compare the
                    # normalized UAST, graph and output, not version metadata.
                    assert data[stage][mode,name][1:]==data['before'][mode,name][1:],(name,stage,mode)
            if group=='guards' and name in REPLACED:
                new=obj(bank/'inputs/thresholds/plan.json')['cases'][name]
                assert new['sha']==item['sha'] and new['runs'][:2]==item['runs'] and len(new['runs'])==6
                corrections[name]=dict(initial=item['expected'],expanded=new['expected'],
                                       reported=data['final']['auto',name][0]['actual'])
                assert corrections[name]['reported']==new['expected']
                continue
            assert item['sha'] not in seen
            seen.add(item['sha'])
            total.update(programs=1, sites=len(item['expected']), executions=3*len(item['runs']))
            for stage in versions:
                row=data[stage]['auto',name][0]
                total[stage]+=len(row['wrong'])
            old=data['before']['auto',name][0]
            new=data['final']['auto',name][0]
            for (line,ref),(a,was),(b,now) in zip(item['expected'],old['actual'],new['actual'],strict=True):
                assert line==a==b
                total['multiple']+=len(ref)>1
                for tag,values in [('old',was),('new',now)]:
                    if values is None:
                        total[tag+'Unknown']+=1
                    else:
                        total[tag+'Missing']+=bool(set(ref)-set(values))
                        total[tag+'Extra']+=bool(set(values)-set(ref))
                records.append([group,name,item['lang'],line,ref,was,now])
        counts[group]=dict(total)
        stages[group]=versions
    assert set(corrections)==REPLACED
    fields=('programs','sites','executions','before','final','multiple','oldMissing','oldExtra',
            'oldUnknown','newMissing','newExtra','newUnknown')
    totals={f:sum(v.get(f,0) for v in counts.values()) for f in fields}
    summary=dict(groups=counts, corrections=corrections, stages=stages, engine=VERSIONS,total=totals)
    return summary,records


def previous(bank):
    old=open_archive(HERE.parents[1]/'validation-20261221/evidence/r13/cases.tar.xz')
    totals=Counter()
    for group,(generator,_,tag) in round13.items():
        plan=verify_inputs(old/group,generator)
        saved=obj(bank/'history'/(group+'.json'))
        assert saved['inputs']==dict(engine=FINAL,plan=digest(old/group/'plan.json'),
                                     reference=digest(old/group/'reference.json'))
        for mode in MODES:
            baseline=obj(old/tag/(mode+'.json'))
            assert set(baseline)==set(plan['cases'])==set(saved[mode])
            for name,item in plan['cases'].items():
                entry=saved[mode][name]
                row=numeric.assess(item,entry['trace'],entry['file'])
                assert entry['expected']==item['expected']
                assert entry['result']==row==baseline[name] and row['ordered'] and not row['wrong']
                assert len(entry['signatures'])==4
        totals.update(programs=len(plan['cases']),sites=sum(len(x['expected']) for x in plan['cases'].values()))
    return dict(totals)


def project(bank):
    # Recheck matching receipts, not the original multi-megabyte project trees.
    inputs=bank/'project-input.json'
    meta=obj(inputs)
    data=obj(bank/'project.json')
    assert data['inputs']==digest(inputs) and data['engine']==FINAL and data['baseline']==readonly
    rows={r['entry']:r for r in data['rows']}
    assert len(rows)==len(data['rows'])==len(meta['build'])
    assert {r['source']:[n for n,_ in r['calls']] for r in rows.values() if r['calls']}==meta['witness']
    counts=Counter()
    for r in rows.values():
        assert r['before']==r['after']==r['single'] and len(r['raw'])==3
        assert r['source'] in meta['files']
        counts.update(r['gaps'])
    for version in ('recast13','recast14'):
        manifest=obj(bank/version/'manifest.json')
        assert manifest['completed']==manifest['total']==len(rows)==len(manifest['results'])
        assert {e['entryId'] for e in manifest['results']}==set(rows)
        for unit in manifest['results']:
            r=rows[unit['entryId']]
            assert unit['sourceFile']==manifest['sourcePath']+'/'+r['source']
            assert unit['conversionDiagnostics']==r['gaps'] and unit['frontend']['actual']=='native'
            assert unit['exitCode']==unit['diagnostics']==0
    summary=dict(commands=len(rows),syntax=0,partial=sum(bool(r['gaps']) for r in rows.values()),
                 counts=dict(counts),witnesses=sum(map(len,meta['witness'].values())))
    assert summary==data['summary']
    return summary


def output(directory,write=False):
    root=directory/'evidence'
    bank=open_archive(root/'paired.tar.xz')
    test=obj(root/'tests.json')
    assert test['patch']==digest(root/'changes.patch') and test['signatures']==VERSIONS
    assert test['observedChecks']==sum(key.endswith('/observed/measure.jsonl') for key in bank.bank)
    assert '290 passing' in test['tests']['analyzer-final'] and '33 passing' in test['tests']['overlap-green']
    data,rows=paired(bank)
    archive=open_archive(root/'checks.tar.xz')
    data.update(regression=previous(archive),recast=project(archive))
    text=StringIO()
    table=csv.writer(text,lineterminator='\n')
    table.writerow(['group','program','language','source_line','observed_values','before','final'])
    for g,n,lang,line,expected,old,new in rows:
        table.writerow([g,n,lang,line,*[json.dumps(v) for v in (expected,old,new)]])
    for name,content in [('summary.json',json.dumps(data,ensure_ascii=False,indent=2)+'\n'),('readings.csv',text.getvalue())]:
        path=directory/name
        if write:
            path.write_text(content)
        else:
            assert path.read_text()==content,path
    print('paired',data['total'])
    print('earlier suites',data['regression'])
    print('Recast',data['recast'])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--write',action='store_true',help='regenerate score tables from the captured observations')
    p.add_argument('--engine',type=Path,help='also match current TypeScript sources and native extractor')
    args=p.parse_args()
    if args.engine:
        assert sig(signature(args.engine.resolve()))==FINAL,'engine differs from the measured candidate'
        tests=obj(HERE.parent/'evidence/tests.json')
        assert all(digest(args.engine/f)==h for f,h in tests['fileHashes'].items())
    output(HERE.parent,args.write)
