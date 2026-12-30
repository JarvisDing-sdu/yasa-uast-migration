"""Re-score the archived observations without running YASA or the example programs."""
import argparse
from collections import Counter
import csv
from io import StringIO
import json
from pathlib import Path
import shlex

from protocol import (CHECKPOINT, FINAL, GROUPS, MID, MODES, OLD, PREVIOUS, ROOT, WITNESSES, assess,
                      check_invocation, digest, numeric, obj, open_archive, previous,
                      sha, sig, signature)
from project import check_calls, identifiers, nodes, normalize
from projects import summary, timers, webp_bindings
from revisit import selected


def witness(base, group, stage):
    name = WITNESSES[group]
    report = base/'auto'/name/'observed/report'
    unit, = obj(report/'analysis-manifest.json')['units']
    folder = report/'units'/unit['unitId']
    raw = obj(folder/'native/tree.json')
    tree = obj(folder/'uast.json')
    ast = {}
    for node in nodes(raw):
        # Clang repeats a shortened referencedDecl with the same id.
        if node.get('kind') and node.get('id') and (node['id'] not in ast or 'inner' in node):
            ast[node['id']] = node
    items = list(nodes(tree))
    def tagged(key):
        return [n for n in items if key in n.get('_meta',{})]
    def original(node):
        return ast[node['_meta']['clang']['id']]
    if group=='sequencing':
        expr, = [n for n in items if n.get('type')=='BinaryExpression' and n['operator']=='&&']
        assert original(expr)['opcode']=='&&' and original(expr['right'])['opcode']=='+='
        operand = original(expr)['inner'][1]
        while operand['kind']=='ParenExpr':
            operand, = operand['inner']
        assert operand['id']==original(expr['right'])['id']
    elif group=='widths':
        casts = tagged('clangIntegerCast')
        assert len(casts)==4
        for cast in casts:
            assert original(cast)['castKind']=='IntegralCast'
            assert original(cast)['type']['qualType']=='unsigned char'
            assert cast['_meta']['clangIntegerCast']==dict(bits=8,unsigned=True)
    elif group=='lifetimes':
        decl, = [n for n in items if n.get('type')=='FunctionDefinition' and
                 n.get('_meta',{}).get('clang',{}).get('type')=='int &(int &)']
        assert original(decl)['name']=='element' and original(decl)['mangledName']
        assert any(n['kind']=='TemplateArgument' for n in original(decl)['inner'])
        call, = [n for n in items if n.get('type')=='CallExpression' and
                 n.get('callee',{}).get('_meta',{}).get('clangDeclarationId')==original(decl)['id']]
        for node in (decl,call):
            assert node['_meta'].get('clangReferenceResult')==('parameter' if stage=='final' else None)
    elif group=='ownership':
        auto = tagged('clangAutomaticDestructor')
        assert len(auto)==int(stage=='final')
        if auto:
            call, = auto
            target = call['callee']
            var = call['_meta']['clangAutomaticDestructor']
            assert ast[var]['kind']=='VarDecl' and target['object']['_meta']['clangDeclarationId']==var
            assert target['_meta']['clangDestructorOwner']=='Guard'
            method = ast[target['property']['_meta']['clangDeclarationId']]
            assert method['kind']=='CXXDestructorDecl' and method['name']=='~Guard'
    elif group=='gates':
        promotions = tagged('clangBooleanToInteger')
        assert len(promotions)==(3 if stage=='final' else 0)
        for item in promotions:
            cast = original(item)
            assert cast['castKind']=='IntegralCast' and cast['type']['qualType']=='int'
            assert cast['inner'][0]['type']['qualType']=='bool'


def measured(bank, group, plan, stage):
    base = bank/stage/group
    worker = obj(base/'worker.json')
    assert sig(worker['engine'])=={'before':OLD,'checkpoint':CHECKPOINT,'final':FINAL,'middle':MID.get(group)}[stage]
    assert worker['observer']==sha(previous.checked_observer().encode())
    assert worker['observedWorker']!=worker['engine'][str(numeric.worker)]
    spec=obj(base/'run.json')
    names=list(plan['cases'])
    modes=MODES
    paired=True
    if stage=='middle' and group!='gates':
        paired=False
        if group=='nested':
            modes=['auto']
        if group=='lifetimes':
            names=['recast-timer-true','recast-timer-false','dependent-name']
        if group=='combinations':
            names=[n for n in names if n.startswith('leave-')]
    assert spec==dict(plan=digest(bank/'inputs'/group/'plan.json'),modes=modes,paired=paired,selection=names)
    results={}
    for mode in modes:
        scores=obj(base/(mode+'.json'))
        assert set(scores)==set(names)
        for name in names:
            item=plan['cases'][name]
            point=base/mode/name
            observed=check_invocation(point,'observed',name,item,mode,item['options'])
            if paired:
                assert observed==check_invocation(point,'control',name,item,mode,item['options'])
                assert not (point/'control/measure.jsonl').exists()
            stamp, source, gaps, _=observed
            row=assess(item,numeric.decode(point/'observed/measure.jsonl'),source)
            assert row['ordered'] and row==obj(point/'observed/result.json')==scores[name]
            results[mode,name]=(row,stamp[1:],gaps)
    if group in WITNESSES and stage!='middle':
        witness(base,group,stage)
    return results


def paired(bank):
    totals, languages, transitions = {}, {'c':Counter(),'cpp':Counter()}, {}
    receipts, seen, names = [], set(), set()
    versions=None
    for group, module in GROUPS.items():
        plan=previous.native_programs(bank/'inputs'/group,module)
        versions=versions or plan['versions']
        assert plan['versions']==versions
        versions_data={s:measured(bank,group,plan,s) for s in ['before','final']}
        if group in MID:
            trial=measured(bank,group,plan,'middle')
            transitions[group]={}
            for mode in MODES:
                partial={name:r for (m,name), (r,_,_) in trial.items() if m==mode}
                if partial:
                    transitions[group][mode]=dict(programs=len(partial),sites=sum(len(v['actual']) for v in partial.values()),
                        wrong={k:v['wrong'] for k,v in partial.items() if v['wrong']})
        counts=Counter()
        for name,item in plan['cases'].items():
            assert item['sha'] not in seen and name not in names
            seen.add(item['sha'])
            names.add(name)
            row=Counter(programs=1,sites=len(item['expected']),executions=3*len(item['runs']),headers=int(bool(item['header'])))
            for stage, by_mode in versions_data.items():
                assert by_mode['auto',name][0]==by_mode['off',name][0]
                values, _, _=by_mode['auto',name]
                row[stage+'Wrong']+=len(values['wrong'])
                row[stage+'ProgramsWithDifferences']+=bool(values['wrong'])
                for mode in MODES:
                    row[stage+'Partial'+mode.title()]+=bool(by_mode[mode,name][2])
            before,after=(versions_data[s]['auto',name][0] for s in ['before','final'])
            same_tree=versions_data['before']['auto',name][1][0]==versions_data['final']['auto',name][1][0]
            row['sameAutoUAST']+=same_tree
            row['sameAutoUASTWithDifferences']+=same_tree and bool(before['wrong'])
            for (line,expected),(i,origin),(j,new) in zip(item['expected'],before['actual'],after['actual'],strict=True):
                assert line==i==j
                row['multiple']+=len(expected)>1
                row['fixed']+=origin!=expected and new==expected
                row['fixedWithSameAutoUAST']+=same_tree and origin!=expected and new==expected
                row['beforeCorrect']+=origin==expected
                row['finalCorrect']+=new==expected
                row['regressed']+=origin==expected and new!=expected
                for key,values in [('before',origin),('final',new)]:
                    if values is None:
                        row[key+'Unknown']+=1
                    else:
                        row[key+'Missing']+=bool(set(expected)-set(values))
                        row[key+'Extra']+=bool(set(values)-set(expected))
                receipts.append([group,name,item['lang'],line,expected,origin,new])
            counts.update(row)
            languages[item['lang']].update(row)
        totals[group]=dict(counts)
    total=Counter()
    for counts in totals.values():
        total.update(counts)
    assert total['programs']==len(seen) and total['sites']==len(receipts)
    assert total['beforeWrong']-total['finalWrong']==total['fixed']-total['regressed']
    for stage in ('before','final'):
        assert total[stage+'Wrong']+total[stage+'Correct']==total['sites']
    assert len(seen)==145 and len(receipts)==487 and total['finalWrong']==0
    return dict(engine=dict(before=OLD,final=FINAL),versions=versions,groups=totals,
                languages=languages,total=dict(total),intermediate=transitions),receipts


def old_observations(bank):
    # Verify traces without pretending these historical regression cases are
    # newly selected tests. The original plans and outputs live in the previous releases.
    sets={}
    for label, groups, source in [
        ('history',previous.round13,ROOT.parent/'validation-20261221/evidence/r13/cases.tar.xz'),
        ('rechecked',previous.GROUPS,PREVIOUS/'evidence/paired.tar.xz'),
    ]:
        original=open_archive(source)
        counts=Counter()
        for group,generator in groups.items():
            if label=='history':
                folder=original/group
                plan=previous.verify_inputs(folder,generator[0])
                names=list(plan['cases'])
                old=original/generator[2]
                score=numeric.assess
            else:
                folder=original/'inputs'/group
                plan=previous.native_programs(folder,generator)
                names=selected(group,plan)
                old=original/'final'/group
                score=assess
            saved=obj(bank/label/(group+'.json'))
            assert saved['inputs']==dict(engine=FINAL,plan=digest(folder/'plan.json'),reference=digest(folder/'reference.json'))
            for mode in MODES:
                baseline=obj(old/(mode+'.json'))
                assert set(saved[mode])==set(names)
                for name in names:
                    item=plan['cases'][name]
                    entry=saved[mode][name]
                    row=score(item,entry['trace'],entry['file'])
                    assert len(entry['signatures'])==4
                    assert row==entry['result']==baseline[name] and row['ordered'] and not row['wrong']
            counts.update(programs=len(names),sites=sum(len(plan['cases'][k]['expected']) for k in names))
        sets[label]=dict(counts)
    assert sets==dict(history=dict(programs=152,sites=912),rechecked=dict(programs=106,sites=568))
    return sets


def bulk_projects(bank):
    data={}
    past=open_archive(PREVIOUS/'evidence/checks.tar.xz')
    old={row['entry']:row for row in obj(past/'project.json')['rows']}
    for name, size, example in [('recast',30,'Recast/Source/Recast.cpp'),('webp',117,'src/dsp/yuv.c')]:
        folder=bank/name
        info=obj(folder/'comparison.json')
        build=obj(folder/'inputs.json')
        meta=obj(folder/'bulk/manifest.json')
        assert info['engine']==FINAL and info['inputs']==digest(folder/'inputs.json')
        assert info['manifest']==digest(folder/'bulk/manifest.json')
        commands={identifiers(e if 'arguments' in e else dict(e,arguments=shlex.split(e['command']))):e['file']
                  for e in build['build']}
        assert len(commands)==len(build['sources'])==len(build['build'])==size==meta['completed']==meta['total']
        assert meta['astBackend']=='clang' and meta['language']=='c-cpp'
        assert meta['coverage']=='compilation_database_entries' and meta['compilationDatabase']
        assert {r['entryId']:r['sourceFile'] for r in meta['results']}==commands
        rows={r['entry']:r for r in info['rows']}
        assert set(commands)==set(rows) and len(info['rows'])==len(meta['results'])==size
        if name=='recast':
            inputs=obj(past/'project-input.json')
            assert build['build']==inputs['build'] and build['db']==inputs['compileCommands']
            assert {r['source']:[n for n,_ in r['calls']] for r in rows.values() if r['calls']}==inputs['witness']
            assert set(info['timerSites']).issubset(build['sources'])
        for r in meta['results']:
            row=rows[r['entryId']]
            assert row['source'] in build['sources'] and meta['sourcePath']+'/'+row['source']==r['sourceFile']
            assert r['exitCode']==r['diagnostics']==0 and r['frontend']['actual']=='native'
            assert r['status']==('partial_conversion' if r['conversionDiagnostics'] else 'no_syntax_errors')
            assert r['conversionDiagnostics']==row['gaps'] and row['batch']==row['single']
            assert len(row['singleSHA'])==len(row['batchSHA'])==len(row['batch']['hash'])==64
            if name=='recast':
                base=old[row['entry']]
                assert base['after']==row['before'] and base['source']==row['source'] and base['gaps']==row['gaps']
                expected=info['timerSites'].get(row['source'],[])
                assert [pair[:2] for pair in row['timers']]==expected
                assert all(line<=end and symbol for line,_,end,symbol in row['timers'])
                assert not row['oldTimers']
            elif row['color']:
                assert row['color']==[['VP8YUVTo'+channel,['VP8Clip8']+['MultHi']*n]
                                      for channel,n in [('R',2),('G',3),('B',2)]]
            if row['source']!=example:
                continue
            raw=(folder/'example.json').read_bytes()
            assert sha(raw)==row['batchSHA'] and normalize(raw,True)==row['batch']
            tree=json.loads(raw)
            if name=='recast':
                original=(folder/'before.json').read_bytes()
                assert normalize(original,True)==row['before'] and sha(original)==base['raw'][1]
                assert timers(json.loads(original),r['sourceFile'],expected)==row['oldTimers']
                assert timers(tree,r['sourceFile'],expected)==row['timers']
                assert check_calls(tree,r['sourceFile'],inputs['witness'][example])==row['calls']
            else:
                assert webp_bindings(tree)==row['color']
        data[name]=summary(info)
    assert data['recast']['linked']==data['recast']['declarations']==30 and data['recast']['oldLinked']==0
    assert data['webp']['colorUnits']==11 and data['webp']['callCopies']==110
    return data


def totals(rows, modules):
    sources = [(name, case) for module in modules for name, case in module.examples()]
    assert len({name for name,_ in sources}) == len(sources)
    assert len({sha(case.build()[0].encode()) for _,case in sources}) == len(sources)
    # Repeated builds, CLI/native and instrumented/control runs are checks on
    # a single location. Never count them as additional data points.
    expected = {(name,case.lang,line) for name,case in sources for line,_ in case.build()[1]}
    assert len(rows)==len(expected) and expected=={(r[1],r[2],r[3]) for r in rows}
    result={}
    for lang in ('c','cpp','all'):
        subset=[case for _,case in sources if lang in ('all',case.lang)]
        fields=[r for r in rows if lang in ('all',r[2])]
        result[lang]=dict(programs=len(subset),executions=sum(3*len(case.runs) for case in subset),
                          sites=len(fields),matching=sum(r[4]==r[6] for r in fields))
    assert result['all']==dict(programs=223,executions=1095,sites=751,matching=751)
    return result


def report(write=False, engine=None):
    from post import EXTRA, check
    evidence=ROOT/'evidence'
    data,rows=paired(open_archive(evidence/'paired.tar.xz'))
    data['followup'],extra=check(open_archive(evidence/'combinations.tar.xz'),measured)
    data['engine']['checkpoint']=CHECKPOINT
    data['newPrograms']=totals(rows+extra,[*GROUPS.values(),*[v[0] for v in EXTRA.values()]])
    data['projects']=bulk_projects(open_archive(evidence/'projects.tar.xz'))
    data['regression']=old_observations(open_archive(evidence/'regression.tar.xz'))
    tests=obj(evidence/'tests.json')
    data['worktreeTests']=tests['passed']
    assert tests['engine']==FINAL and tests['patch']==digest(evidence/'changes.patch')
    assert tests['checkpoint']==CHECKPOINT and tests['checkpointPatch']==digest(evidence/'checkpoint.patch')
    assert tests['before']==OLD and tests['beforePatch']==digest(PREVIOUS/'evidence/changes.patch')
    assert tests['typecheck']['exitCode']==0
    assert tests['passed']==sum(batch['passed'] for batch in tests['groups'])
    assert sorted(tests['files'])==sorted(f for batch in tests['groups'] for f in batch['files'])
    if engine:
        assert sig(signature(engine))==FINAL
        for rel, stamp in tests['files'].items():
            assert digest(engine/rel)==stamp,rel
    buffer=StringIO(newline='')
    writer=csv.writer(buffer,lineterminator='\n')
    writer.writerow(['group','program','language','line','reference','comparison_stage','comparison_values','final'])
    for stage,entries in [('before',rows),('checkpoint',extra)]:
        for group,program,language,line,reference,start,end in entries:
            comparison=['',''] if group=='renaming' else [stage,json.dumps(start)]
            writer.writerow([group,program,language,line,json.dumps(reference),*comparison,json.dumps(end)])
    texts={'summary.json':json.dumps(data,indent=2,ensure_ascii=False)+'\n','readings.csv':buffer.getvalue()}
    for file,text in texts.items():
        if write:
            (ROOT/file).write_text(text)
        else:
            assert (ROOT/file).read_text()==text,file
    print('Development cases',data['total'])
    print('All new cases',data['newPrograms'])
    print('Additional checks',data['followup'])
    print('Earlier groups',data['regression'])
    print('Bulk vs single',data['projects'])


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--engine',type=Path)
    p.add_argument('--write',action='store_true',help='generate summary.json and readings.csv')
    args=p.parse_args()
    report(args.write, args.engine.resolve() if args.engine else None)
