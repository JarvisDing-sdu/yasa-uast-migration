"""Rebuild the readout table from program text, native stdout, and paired Engine outputs."""
from collections import Counter
import csv
import json
from pathlib import Path

from benchmark import PLAN, PRIOR, BEFORE, AFTER, obj, sig, digest, scope
from audit_values import check_library, check_pair, check_controls
from controls import synthetic, render
from samples import cases
from repair_cases import extra
from protocol import numeric, previous
from project import nodes
from export import command


def witness(folder, mode):
    dump = obj(folder/'dump.json')[mode]
    path = folder/('dump-'+mode+'.json')
    tree = obj(path)
    db, = obj(folder/'compile_commands.json')
    main = Path(db['file'])
    args = command(main.parent/'compile_commands.json', main, main.parent/path.name, '--dumpAST')
    assert dump['command']==args+(['--nativeExtractor','off'] if mode=='off' else [])
    assert dump['sha']==digest(path) and dump['code']==0
    assert tree['type']=='CompileUnit' and not tree['_meta']['parseErrors']
    assert dump['partial']==tree['_meta']['clangBackend']['unsupported']=={}
    assert obj(folder/'declaration.json')['name']=='bump'
    defs = [v for v in nodes(tree) if v.get('type')=='FunctionDefinition' and (v.get('id') or {}).get('name')=='bump']
    assert len(defs)==dump['definition']
    return len(defs)


def audited_workers(bank, versions, original):
    assert (original/'observer.cjs').read_text()==previous.checked_observer()
    src = original/'worker.ts'
    assert (original/'instrument.ts').read_text()==src.read_text().replace(numeric.entry,numeric.entry+'\n'+numeric.hook)
    for folder,label in [(bank,'new'),(bank/'original','old')]:
        info = obj(folder/'worker.json')
        files = versions[label]
        assert info['baseWorker']==files[str(numeric.worker)]==digest(src)
        assert info['observer']==digest(original/'observer.cjs')
        assert info['worker']==digest(original/'instrument.ts')
        assert info['observed']==sig({**files,str(numeric.worker):info['worker']})
        assert info['version']==sig(files)


def summarize(rows):
    count = lambda label: dict(sorted(Counter(x[label] for x in rows if x[label]).items()))
    programs = {(r['group'],r['program']) for r in rows}
    partial = {(r['group'],r['program']) for r in rows if r['stage']=='partial'}
    return dict(programs=len(programs), partial=len(partial), points=len(rows),
                partialOff=len({(r['group'],r['program']) for r in rows if r.get('offStage')=='partial'}),
                previous=count('oldResult'), auto=count('result'), off=count('offResult'),
                different=sum(x['auto']!=x['off'] or x['result']!=x['offResult'] for x in rows))


def rebuild(bank, versions, original, deep):
    audited_workers(bank,versions,original)
    readings = obj(bank/'values.json')
    assert readings['engine']==AFTER and readings['baseline']==BEFORE
    index = {(r['group'],r['name']):r for r in readings['samples']}
    assert len(index)==len(readings['samples'])==101
    rows, recovered = [], []
    historical = {(r['project'],r['case'],int(r['location'])):r for r in csv.DictReader(
        (PRIOR.parent/'values.csv').read_text().splitlines()) if r['run']=='base'}
    old_control = {row['name']:row for row in check_controls(bank/'original',deep)}
    previous_controls = {row['name']:row for row in csv.DictReader(
        (PRIOR.parent/'controls.csv').read_text().splitlines())}
    assert set(previous_controls)==set(old_control)
    for label, old in old_control.items():
        assert all(json.loads(previous_controls[label][k])==old[k] for k in ('auto','off','autoStatus','offStatus'))
    common = {n:(lang,pre,body,values,h) for n,lang,pre,body,values,h in synthetic()}
    additional = {n:(lang,pre,body,values,{}) for n,lang,pre,body,values in extra()}
    inputs = []
    for project in PLAN:
        base = bank/project
        info, _ = scope.verify(base)
        assert {**info,'engine':BEFORE}==obj(bank/'original'/project/'scope.json')
        # This also checks the two native runs with before/after observations.
        verified = check_library(bank,project,False)
        initial = {(x['case'],x['location']):x for x in verified}
        for name,*_ in cases(project,Path(info['root'])):
            inputs.append((project,name,Path(project)/'samples'/name,initial))
    inputs.extend((g,n,Path(g)/n,{}) for g,s in [('controls',common),('extra',additional)] for n in s)
    assert len(inputs)==len(index)
    for group, name, path, initial in inputs:
        rec = index.pop((group,name))
        folder = bank/path
        item = obj(folder/'input.json')
        assert item['source']==rec['source'] and item['lang']==rec['language']
        prior = bank/'original'/path
        existing = group not in ('jolt','extra')
        if existing:
            for f in ('native.json','input.json','profile.json','rules.json','compile_commands.json','main.'+item['lang']):
                assert (prior/f).read_bytes()==(folder/f).read_bytes()
        controls = group in ('controls','extra')
        if controls:
            lang,pre,body,values,headers = (common if group=='controls' else additional)[name]
            text, expected = render(lang,pre,body,values)
            assert item['name']==name and item['lang']==lang and item['expected']==expected
            assert item['read']==[list(v) for v in values] and (folder/('main.'+lang)).read_text()==text
            assert all((folder/f).read_text()==value for f,value in headers.items())
            assert all(opt in r['command'] for opt,r in zip(['-O0','-O2'],obj(folder/'native.json'),strict=True))
            if headers:
                for mode in ['auto','off']:
                    recovered.append(dict(sample=name, mode=mode, old=witness(prior,mode),
                                          new=witness(folder,mode)))
        if existing and not controls:
            prior_points = check_pair(prior,'auto',item,deep)['assessment']['points']
        elif group=='controls':
            prior_points = [dict(seen=[v],status=s) for v,s in zip(old_control[name]['auto'],
                                                              old_control[name]['autoStatus'],strict=True)]
        else:
            prior_points = [dict(seen=[None],status='') for _ in item['expected']]
        methods = {}
        for m in ('auto','off'):
            data = check_pair(folder,m,item,deep)
            assert data['frontend']['requested']==m
            assert data['frontend']['actual']=={'auto':'native','off':'cli'}[m]
            assert not data['parse']
            score = data['assessment']
            assert rec['readings'][m]==dict(stage=data['stage'],exit={'complete':0,'partial':2}[data['stage']],
                backend=data['frontend']['actual'],canonical=data['canonical'],points=score['points'],other=score['other'])
            methods[m] = score['points']
        for (expr,value), first, second, old in zip(item['read'],methods['auto'],methods['off'],prior_points,strict=True):
            line = first['line']
            assert first['reference']==second['reference']==[value] and second['line']==line
            origin = initial.get((name,line),{})
            if group in PLAN:
                assert origin['expected']==value and origin['expression']==expr
            if existing and group in PLAN:
                record = historical.pop((group,name,line))
                assert record['expression']==expr and record['status']==old['status'] and int(record['expected'])==value
                assert record['slot']==origin['slot']
                assert record['observed']==('unknown' if old['seen'][0] is None else str(old['seen'][0][0]))
            def show(point):
                seen, = point['seen']
                return ('unknown' if seen is None else '|'.join(map(str,seen))) if point['status'] else ''
            rows.append(dict(group=group,program=name,lang=item['lang'],line=line,expression=expr,
                   before=origin.get('before'),category=origin.get('slot','control'),expected=value,
                   old=show(old),oldResult=old['status'],auto=show(first),result=first['status'],
                   off=show(second),offResult=second['status'],stage=rec['readings']['auto']['stage'],
                   offStage=rec['readings']['off']['stage']))
    assert not index and not historical
    stats = {g:summarize([r for r in rows if r['group']==g]) for g in [*PLAN,'controls','extra']}
    selected = [r for r in rows if r['group'] in PLAN and r['group']!='jolt']
    stats['paired'] = summarize(selected)
    stats['slots'] = {c:summarize([r for r in selected if r['category']==c])
                      for c in ['changed','unchanged','other']}
    stats['all'] = summarize(rows)
    assert len({(r['group'],r['program'],r['line']) for r in rows})==len(rows)
    assert sum(s['points'] for s in stats['slots'].values())==stats['paired']['points']
    assert sum(stats['paired']['previous'].values())==stats['paired']['points']
    assert all(r['oldResult']=='' for r in rows if r['group'] in ('extra','jolt'))
    stats['headerChecks'] = recovered
    return stats,rows
