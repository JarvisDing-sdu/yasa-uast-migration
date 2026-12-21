"""Recompute the selected value comparisons from native stdout and observer events."""
from collections import Counter
from compression import zstd
from pathlib import Path
import json
import re

from scope import PLAN, verify, obj, digest, sha, identifiers
from controls import synthetic,render
from samples import cases,source
from inspect_trees import command as dump
from protocol import numeric
from observe import check,summarize
from readback import command
from project import nodes
from prestate import augmented, compare


def check_side(folder,mode,label,item,deep):
    out=folder/mode/label
    request=obj(out/'request.json')
    cmd=request['command']
    entry,=obj(folder/'compile_commands.json')
    actual=Path(entry['file'])
    target=Path(cmd[-1])
    assert cmd==command(actual,actual.parent,mode,target)
    assert actual.parent.name==folder.name and actual.name=='main.'+item['lang']
    assert obj(folder/'profile.json')==dict(version=1,profileId=item['name'],
        units=[dict(entryId=identifiers(entry),domainId=item['name'])])
    assert obj(folder/'rules.json')==[dict(checkerIds=['taint_flow_c_cpp_input'],sources={},sinks={})]
    manifest=out/'analysis-manifest.json'
    md=obj(manifest)
    unit,=md['units']
    domain,=md['domains']
    assert md['profileId']==unit['domainId']==domain['domainId']==item['name']
    assert domain['entryPointCount']>0 and unit['sourceFile']==str(actual)
    assert md['nativeExtractor']==mode and md['inputs']==dict(compileCommands=digest(folder/'compile_commands.json'),
          buildProfile=digest(folder/'profile.json'),ruleConfig=digest(folder/'rules.json'))
    assert request['code']==(2 if md['status']=='partial' else 0)
    measured=obj(out/'result.json')
    assert measured['stage']==md['status'] and measured['parse']==0
    assert measured['frontend']['actual']==('native' if mode=='auto' else 'cli')
    if deep:
        saved=[zstd.decompress((out/name).read_bytes()) for name in ['uast.json.zst','callgraph.json.zst','report.sarif.zst']]
        proof=check(md,*map(json.loads,saved),target,actual,[digest(manifest),*map(sha,saved)])
        assert proof=={k:v for k,v in measured.items() if k!='assessment'}
    else:
        assert measured['raw'][0]==digest(manifest)
    trace=out/'measure.jsonl'
    if label=='control':
        assert not trace.exists() and 'assessment' not in measured
    else:
        score=summarize(item['expected'],numeric.decode(trace),actual)
        assert score==measured['assessment'] and score['ordered'] and not score['other']
        assert all(len(p['seen'])==1 for p in score['points'])
    return measured


def check_pair(folder,mode,item,deep):
    ref=obj(folder/'native.json')
    assert len(ref)==2
    for run in ref:
        assert run['exit']==run.get('result',0)==0 and re.fullmatch('[0-9a-f]{64}',run['binary'])
        actual=[[int(line),[int(value)]] for line,value in (row.split() for row in run['output'].splitlines())]
        assert actual==item['expected']
    script=folder/('main.'+item['lang'])
    assert digest(script)==item['source']
    plain=check_side(folder,mode,'control',item,deep)
    obs=check_side(folder,mode,'observed',item,deep)
    # Raw hashes include the per-process Clang pointer values and clock fields.
    # They are checked against their own artifacts before cross-run comparison.
    assert {k:v for k,v in plain.items() if k!='raw'}=={k:v for k,v in obs.items() if k not in ('assessment','raw')}
    return obs


def check_library(bank,name,deep):
    folder=bank/name
    s,cmds=verify(folder)
    origin=Path(s['root'])
    root=folder/'samples'
    table=[]
    for label,headers,body,values in cases(name,origin):
        box=root/label
        item=obj(box/'input.json')
        key=item['origin']
        text,expected=source(headers,body,values)
        assert item['expected']==expected and item['name']==name+'-'+label
        assert item['read']==[list(p) for p in values] and (box/('main.'+item['lang'])).read_text()==text
        assert (root/('read.'+item['lang'])).read_text()==numeric.helper
        selected=cmds[key]
        entry,=obj(box/'compile_commands.json')
        assert selected['file']==str(origin/PLAN[name]['main'])
        args=selected['arguments'][:-4]
        assert entry['directory']==selected['directory'] and entry['arguments']==[*args,'-c',entry['file']]
        for i,r in enumerate(obj(box/'native.json')):
            helper=Path(entry['file']).parent.parent/('read.'+item['lang'])
            assert r['command'][:-1]==[*args,*(['-O0'] if i else []),'-ffunction-sections','-fdata-sections',
                entry['file'],str(helper),'-Wl,--gc-sections','-lm','-o']
        obs=check_pair(box,'auto',item,deep)
        changed=augmented(name,label,text,values)
        initial={}
        if changed:
            before=box/('before.'+item['lang'])
            item_before=obj(box/'before.json')
            assert before.read_text()==changed and digest(before)==item_before['source']
            prior=obj(box/'native.json')
            for new,old in zip(item_before['trials'],prior,strict=True):
                original=entry['file']
                replacement=str(Path(original).with_name(before.name))
                assert new['command'][:-1]==[replacement if x==original else x for x in old['command'][:-1]]
            initial=compare(item_before['trials'],name,prior)
            assert initial==item_before['initial']
        group='trial' if name=='jolt' else 'base'
        for (expr,value),p in zip(values,obs['assessment']['points'],strict=True):
            assert p['reference']==[value]
            table.append(dict(run=group,project=name,language=item['lang'],case=label,location=p['line'],
                expression=expr,before=initial.get(expr),expected=value,observed=p['seen'][0],status=p['status'],
                slot=('changed' if value!=initial[expr] else 'unchanged') if expr in initial else 'other',stage=obs['stage'],
                driverGaps=sum(obs['gaps'].values())))
    return table


def check_controls(bank,deep):
    root=bank/'controls'
    base=obj(root/'results.json')
    rows=[]
    for tag,lang,pre,body,values,headers in synthetic():
        folder=root/tag
        text,expected=render(lang,pre,body,values)
        item=obj(folder/'input.json')
        assert item['name']==tag and item['lang']==lang and item['expected']==expected
        assert (folder/('main.'+lang)).read_text()==text
        assert all((folder/name).read_text()==data for name,data in headers.items())
        assert all(flag in result['command'] for result,flag in zip(obj(folder/'native.json'),['-O0','-O2'],strict=True))
        row=dict(name=tag,expected=[v for expr,v in values])
        for mode in ('auto','off'):
            outcome=check_pair(folder,mode,item,deep)
            seen=[point['seen'] for point in outcome['assessment']['points']]
            assert seen==base[tag][mode]
            row[mode]=[s[0] for s in seen]
            row[mode+'Status']=[point['status'] for point in outcome['assessment']['points']]
            if headers:
                r=obj(folder/'dump.json')[mode]
                raw=folder/('dump-'+mode+'.json')
                tree=obj(raw)
                assert r['sha']==digest(raw) and r['code']==0
                assert tree['type']=='CompileUnit' and not tree['_meta']['parseErrors']
                assert r['partial']==tree['_meta']['clangBackend']['unsupported']=={}
                assert obj(folder/'declaration.json')['name']=='bump'
                entry,=obj(folder/'compile_commands.json')
                file=Path(entry['file'])
                cmd=dump(file.parent/'compile_commands.json',file,file.parent/raw.name,'--dumpAST')
                assert r['command']==cmd+(['--nativeExtractor','off'] if mode=='off' else [])
                defs=[x for x in nodes(tree) if x.get('type')=='FunctionDefinition' and (x.get('id') or {}).get('name')=='bump']
                assert len(defs)==r['definition']
                driver=json.loads(zstd.decompress((folder/mode/'control/uast.json.zst').read_bytes()))
                names=[x['_meta']['clang'].get('mangledName') for x in nodes(driver) if x.get('type')=='FunctionDefinition']
                row[mode+'Defs']=[len(defs),names.count('_Z4bumpi')]
        rows.append(row)
    assert len(rows)==len(base)
    return rows
