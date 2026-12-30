"""Check project-level IDs, artifacts, raw AST comparisons and the isolated option trial."""
from collections import Counter
from compression import zstd
import json
from pathlib import Path
from scope import PLAN, FINAL, HERE, ADAPTATION, obj, digest, verify, sha, sig
from inspect_trees import tree_info
from export import command
from comparison import OPTIONS, PATH
from occurrences import stats
from census import KEYS, uast_sites
from anchors import recalc, relevant
from headers import totals, SIGNATURES, QUERIED
from focus import review
from protocol import previous,numeric


def compressed(path):
    return json.loads(zstd.decompress(path.read_bytes()))


def engine_versions(bank):
    v=obj(bank/'versions.json')
    assert sig(v['sources'])==v['engine']==FINAL
    assert v['previous_patch']==digest(ADAPTATION/'validation-20261221-semantics/evidence/changes.patch')
    assert v['plan']==digest(HERE/'plan.json') and v['releases']==digest(HERE/'projects.json')
    assert (bank/'observer.cjs').read_text()==previous.checked_observer()
    assert digest(bank/'worker.ts')==v['sources'][str(numeric.worker)]
    assert (bank/'instrument.ts').read_text()==(bank/'worker.ts').read_text().replace(numeric.entry,numeric.entry+'\n'+numeric.hook)
    variant=obj(bank/'jolt/compat/variant.json')
    assert variant['base']==FINAL and variant['file']==PATH and variant['options']==list(OPTIONS)
    assert variant['patch']==digest(bank/'jolt/compat/comparison.patch')
    assert v['sources'][PATH]==variant['before']
    second={**v['sources'],PATH:variant['after']}
    assert sig(second)==variant['engine']
    for code in [v['sources'],second]:
        stamp=sig(code)
        m=obj(bank/('worker-'+stamp[:12]+'.json'))
        assert m['version']==stamp and m['worker']==digest(bank/'instrument.ts') and m['observer']==digest(bank/'observer.cjs')
        assert sig({**code,str(numeric.worker):m['worker']})==m['observed']
    orig=bank/'earlier/openal'
    if (orig/'build.json').exists():
        failed=obj(orig/'build.json')
        assert [p['exit'] for p in failed['phases']]==[0,1]
        assert all(digest(orig/(p['stage']+'.log'))==p['log'] for p in failed['phases'])
        assert "unknown type name 'uint8_t'" in (orig/'build.log').read_text()
    assert digest(HERE/'clang_sites.cpp')==obj(bank/'reader.json')['source']
    return {**{k:v[k] for k in ('engine','uast','project','engine_base')},'trial':variant['engine']}


def verify_anchors(base,box,meta,commands,rows,trees):
    name=meta['name']
    result={}
    for section in ('anchor','focus'):
        folder=base/section
        if section=='focus' and name not in ('libxmp','assimp','openal'):continue
        record=obj(folder/'facts.json')
        key=record['unit']
        raw=zstd.decompress((folder/'batch.json.zst').read_bytes())
        assert record['tree']==sha(raw)==trees[key]['rawSHA']
        assert tree_info(raw,rows[key],commands[key],Path(meta['root']).parents[1]/'receipts'/name/'target.json')==trees[key]
        decoded=json.loads(raw)
        if section=='focus':
            blob=zstd.decompress((folder/'declaration.json.zst').read_bytes())
            assert sha(blob)==record['raw']
            checked=review(name,json.loads(blob),decoded)
            assert record['result']==checked
            result['focus']=checked
            continue
        catalog=obj(folder/'raw.json')
        assert catalog['key']==key and catalog['originSHA']==meta['files'][PLAN[name]['origin']]
        assert all(q['exit']==0 and q['command'][-1]==commands[key]['file'] for q in catalog['calls'])
        assert len(obj(folder/'expanded.json'))==catalog['calls'][0]['lines']>0
        blob=zstd.decompress((folder/'uast.json.zst').read_bytes())
        assert sha(blob)==record['excerpt']
        defs=json.loads(blob)
        assert relevant(decoded,name,Path(meta['root']))==defs
        facts=recalc(name,folder,defs)
        assert facts==record['facts']
        result['expressions']=[[r['name'],r['type'],r['status']] for r in facts]
        if name=='assimp':
            for label in ('component1','component3'):
                driver=compressed(base/'samples'/label/'auto/control/uast.json.zst')
                defs=relevant(driver,name,Path(meta['root']))
                tests=recalc(name,folder,defs)
                assert tests==obj(folder/(label+'-facts.json'))
                result[label]=[r['status'] for r in tests]
        del decoded,raw
    return result


def check_headers(base,commands,rows,trees):
    hdr=obj(base/'header-sites.json')
    assert set(hdr['units'])=={k for k,v in commands.items() if not v['file'].endswith('.c')}
    statuses=Counter()
    for k,item in hdr['units'].items():
        assert item['exit']==0 and item['tree']==trees[k]['rawSHA']
        args=commands[k]['arguments']
        assert item['command']==sig([*args[:-4],'-fsyntax-only','-Xclang','-ast-dump=json','-Xclang','-ast-dump-filter','-Xclang',QUERIED,args[-1]])
        if not item['reference']:continue
        assert item['preprocess']==sig([*args[:-4],'-E',args[-1]]) and item['reference']==sorted(SIGNATURES)
        assert item['markers'][-1][3]==PLAN['assimp']['origin']
        angle=any('3' in step[4] and '<assimp/' in step[2] for step in item['markers'])
        statuses[('angle' if angle else 'other')+('-found' if item['observed'] else '-absent')]+=1
        if not item['observed'] and rows[k]['status']=='no_syntax_errors':statuses['silent']+=1
    assert hdr['totals']==totals(hdr['units'])
    return {**hdr['totals'],**statuses}


def verify_reference(folder,key,cmd,row,tree,record,reader):
    assert record['readerId']==reader and record['tree']==tree['rawSHA']
    ref=record['clang']
    assert record['run']['compiler']==record['run']['reader']==0
    assert record['run']['command']==sig([*cmd['arguments'][:-4],'-fsyntax-only','-Xclang','-ast-dump=json',cmd['file']])
    assert record['run']['reference']==sha(''.join(f'{kind}\t{line}\t{value}\n' for kind,line,value in ref).encode())
    for collection in (ref,record['uast']):
        assert collection==sorted(collection) and len({tuple(r) for r in collection})==len(collection)
        assert all(kind in KEYS and type(line) is int and line>0 and value for kind,line,value in collection)
    ref=set(map(tuple,ref))
    measured=set(map(tuple,record['uast']))
    return ref,measured


def check_one(bank,versions,name,trial=False):
    base=bank/name
    box=base/'compat' if trial else base
    expected=versions['trial' if trial else 'engine']
    meta,commands=verify(base)
    path=Path(meta['root'])
    keyname=name+('-compat' if trial else '')
    target=path.parents[1]/'receipts'/name/'target.json'
    log=obj(box/'export.json')
    assert log['engine']==expected and log['scope']==digest(base/'scope.json')
    cmd=log['command']
    assert cmd==command(target,path,path.parents[1]/'batch'/keyname,'--dumpAllAST',int(cmd[cmd.index('--workerCount')+1]))
    manifest=obj(box/'manifest.json')
    assert manifest['astBackend']=='clang' and manifest['language']=='c-cpp' and manifest['compilationDatabase']==str(target)
    assert manifest['sourcePath']==str(path) and manifest['coverage']=='compilation_database_entries'
    assert len(commands)==manifest['completed']==manifest['total']==len(manifest['results'])
    rows={r['entryId']:r for r in manifest['results']}
    assert set(rows)==set(commands)
    trees=obj(box/'check-trees.json')
    single=obj(box/'single-trees.json') if trees else {}
    mismatches=obj(box/'identities.json') if trees else {}
    assert set(trees)==set(log['outputs'])==set(single)=={k for k,r in rows.items() if r['exitCode']==0}
    assert set(mismatches)=={k for k,r in single.items() if not r['same']}
    assert log['exit']==(0 if len(trees)==len(commands) else 2)
    census=compressed(box/'census.json.zst') if trees else {}
    assert set(census)==set(trees)
    reader=obj(bank/'reader.json')['binary']
    inv={k:v.get('conversionDiagnostics',{}) for k,v in rows.items()}
    extras={}
    if trees:
        stats_meta=obj(box/'sites.json')
        locations=zstd.decompress((box/'sites.json.zst').read_bytes())
        assert sha(locations)==stats_meta['hash'] and stats(json.loads(locations),inv)==stats_meta['categories']
        extras['occurrences']=stats_meta['categories']
        extras.update(verify_anchors(base,box,meta,commands,rows,trees))
        if name=='assimp':extras['headers']=check_headers(base,commands,rows,trees)
        for section in ('anchor','focus'):
            if not (base/section/'facts.json').exists():continue
            k=obj(base/section/'facts.json')['unit']
            seen=uast_sites(compressed(base/section/'batch.json.zst'),commands[k]['file'])
            assert [list(s) for s in seen]==census[k]['uast']
    totals=[]
    losses=[]
    for k,row in rows.items():
        source=row['sourceFile']
        item=commands[k]
        assert source==item['file']
        rel=str(Path(source).relative_to(path))
        lang='c' if source.endswith('.c') else 'cpp'
        assert lang==row['language']
        common=dict(run='trial' if trial else 'base',project=name,language=lang,entryId=k,file=rel,
                    lines=meta['lines'][rel],status=row['status'],error=row.get('error',''))
        if k not in trees:
            assert row['status']=='failed' and row['exitCode']!=0 and row['output'] is None
            totals.append(common)
            continue
        t=trees[k];s=single[k]
        assert s['engine']==expected and s['entryId']==k and s['exit']==0
        assert s['command']==command(target,source,s['command'][-1],'--dumpAST')
        assert row['output']==k+'.json' and log['outputs'][k][:2]==[t['bytes'],t['rawSHA']] and t['bytes']>0
        assert t['root']==s['tree']['root']=='CompileUnit'
        assert row['frontend']==t['frontend'] and row['conversionDiagnostics']==t['unsupported']
        assert row['diagnostics']==t['syntax']
        assert all(t[q]==s['tree'][q] for q in ('syntax','unsupported','topLevel'))
        assert t['normal']['roles']==s['tree']['normal']['roles']
        assert s['same']==(t['normal']==s['tree']['normal'])
        assert s['tree']['frontend']['actual']==t['frontend']['actual']
        if t['syntax']==0:assert row['status']==('partial_conversion' if inv[k] else 'no_syntax_errors')
        ref,measured=verify_reference(box,k,item,row,t,census[k],reader)
        assert census[k]['sourceSHA']==meta['files'][rel]
        misses=ref-measured
        losses.extend([[name,rel,*v] for v in sorted(misses)])
        delta=mismatches.get(k)
        classes='same'
        if delta:
            assert delta['batch']==t['rawSHA'] and delta['single']==s['tree']['rawSHA']
            classes=delta['classification']
            supplement=delta['supplement']
            assert {tuple(r) for r in supplement['singleSites']}==measured
            assert supplement['sameMultiset']
            if not supplement['ordered']:classes+='-order'
        facts={cat+'_'+metric:sum(a==cat for a,_,_ in source_set) for cat in KEYS
               for metric,source_set in [('ref',ref),('found',ref&measured)]}
        totals.append(dict(**common,syntax=t['syntax'],frontend=t['frontend']['actual'],
            warnings=sum(t['warnings'].values()),gaps=sum(inv[k].values()),categories=inv[k],
            tree=t['rawSHA'],individual=s['tree']['rawSHA'],comparison=classes,
            reference=len(ref),found=len(ref&measured),**facts))
    return totals,dict(misses=losses,**extras)
