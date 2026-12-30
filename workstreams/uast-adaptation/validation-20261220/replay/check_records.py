"""Recompute counts from the archived receipts. No local Clang, bench checkout or network needed."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json, re
from zipfile import ZipFile

if not __debug__:
    raise RuntimeError('assertions required')
here = Path(__file__).resolve().parent
evidence = here.parent / 'evidence'
development = 'deflate qhull flac glog pugixml opensubdiv'.split()
projects = development + ['leptonica','exr','mesh']
base = {p:'probe20' if p in development[:3] else 'probe20b' for p in development}
phases = {
    'initial': base,
    'accepted_flags': dict(base,flac='probe20c'),
    'first_fix': dict.fromkeys(development,'final20'),
    'first_seen_after_freeze': {'leptonica':'hold20','exr':'hold20b','mesh':'blind22'},
    'final_development': dict.fromkeys(development,'final23'),
    'final': {p:'finalexr' if p=='exr' else 'final23' for p in projects}
}
valid = re.compile('[a-f0-9]{64}').fullmatch

def sha(data):
    return sha256(data).hexdigest()

def values(rows):
    pairs=Counter()
    for row in rows:
        sites=row['observations']
        assert len(sites)==len(set(sites))==len(row['expected'])
        assert set(row['raw'])<=set(sites)
        observed=''.join('1' if i in row['raw'] else '0' for i in sites)
        assert observed==row['actual']
        assert sorted(i for i in sites if row['raw'].count(i)>1)==row['duplicates']
        pairs.update(zip(row['expected'],observed))
    return dict(cases=len(rows), checks=sum(pairs.values()), marked=pairs['1','1'], clear=pairs['0','0'],
                missed=pairs['1','0'], incorrect=pairs['0','1'], duplicate_sites=sum(len(x['duplicates']) for x in rows),
                partial=[x['case'] for x in rows if x['status']=='partial'])

def counts(rows):
    exported=[r for r in rows if 'raw' in r]
    issues=Counter()
    for r in exported:
        assert r['root']=='CompileUnit' and r['syntax']==0
        assert r['status']==('partial_conversion' if r['gaps'] else 'no_syntax_errors')
        issues.update(r['gaps'])
    assert all(r['status']=='failed' and r['error'] for r in rows if 'raw' not in r)
    return dict(units=len(rows),files=len({r['file'] for r in rows}),roots=len(exported),
                syntax=sum(r['syntax'] for r in exported),partial=sum(bool(r['gaps']) for r in exported),
                by_language=dict(Counter(r['language'] for r in rows)),
                native=sum(r['native'] for r in exported),verified_pairs=sum('single' in r for r in exported),
                matching=sum('single' in r and r['single']==r['bulk'] for r in exported),
                structural=sum('equivalent' in r for r in exported),
                unresolved_differences=sum('difference' in r for r in exported),
                witnesses=sum(len(r.get('witness',[])) for r in exported),occurrences=sum(issues.values()),
                categories=dict(issues.most_common()))

def summarize(z):
    read=lambda key:json.loads(z.read(key))
    assert len(z.namelist())==len(set(z.namelist())) and z.testzip() is None
    scope=read('inputs/scope21.json')
    assert sha(z.read('replay/expect.md'))==scope['witness']
    assert set(scope['projects'])==set(projects)
    env=read('versions.json')
    assert sha(z.read('patches/final23.patch'))==env['engine_patch_sha256']
    frozen = read('inputs/frozen.json')
    for items in frozen.values():
        for path,val in items.items():
            assert sha(z.read(path))==val,path
    observations={}
    paired={}
    for tag in ('matched23','tested23','paired-matched','paired-final23'):
        extra=tag.startswith('paired-')
        oracle=read('samples/crosscheck.json' if extra else 'samples/oracle.json')
        data=read('samples/'+tag+'.json')
        assert len(data)==len(oracle)==len({r['case'] for r in data})
        for r in data:
            case=r['case']
            prefix='samples/'+tag+'/'+case+'/'
            tree=read(prefix+'tree.json')
            run=read(prefix+'analysis-manifest.json')
            assert run['language']=='c-cpp' and run['astBackend']=='clang'
            unit,=run['units']
            assert unit['domainId']==case and run['status']==r['status']
            assert unit['frontend']['actual']==r['frontend']
            observed=[]
            for item in read(prefix+'report.sarif')['runs']:
                for event in item['results']:
                    loc=event['locations'][0]['physicalLocation']
                    assert loc['artifactLocation']['uri']==unit['sourceFile']
                    assert event['sinkInfo']['sinkRule']=='observe_value'
                    observed.append(loc['region']['startLine'])
            assert sorted(observed)==r['raw']
            assert tree['type']=='CompileUnit' and not tree['_meta']['parseErrors']
            assert tree['_meta']['clangBackend']['unsupported']==r['gaps']
            assert tree['_meta']['compilerDump']['frontend']['actual']==r['frontend']
            assert r['frontend']=='native'
            assert r['expected']==oracle[case]['expected']
            assert oracle[case]['compiled']==[r['expected']]*2
            source=z.read('samples/source/'+case)
            assert sha(source)==r['source']
            runtime=z.read('samples/runtime/'+case)
            assert sha(runtime)==oracle[case]['sha256']
            assert runtime.split(b'\n',4)[-1]==source.split(b'\n',1)[-1]
            lines = source.decode().splitlines()
            observables = [i for i,s in enumerate(lines,1) if 'observe_value(' in s and i > 1]
            assert observables==r['observations']
            if not extra:
                labels={'marked':'1','clear':'0'}
                assert r['expected']==''.join(labels[lines[i-1].strip().split('// ')[-1]] for i in observables)
            assert r['status']==('partial' if r['gaps'] else 'complete')
            assert r['status'] in ('complete','partial')
        group = paired if extra else observations
        group[tag] = dict(all=values(data), c=values([r for r in data if r['case'].endswith('-c')]),
                                 cpp=values([r for r in data if not r['case'].endswith('-c')]))
    for group in (observations, paired):
        before,after=group
        for a,b in zip(read('samples/'+before+'.json'),read('samples/'+after+'.json'),strict=True):
            assert all(a[k]==b[k] for k in ('case','source','observations','expected'))
    for name in ('oracle','tested23','crosscheck','paired-final23'):
        assert z.read('repeat/'+name+'.json')==z.read('samples/'+name+'.json')
    for lang in ('c','cpp'):
        a,b=(z.read('samples/source/'+prefix+lang) for prefix in ('same-','other-'))
        assert len(a)==len(b) and [(i,j) for i,j in zip(a,b) if i!=j]==[(ord('a'),ord('b'))]
    result={'environment':env,'readbacks':observations,'paired_readbacks':paired,'phases':{},'targets':{}}
    finalrows=[]
    for phase,group in phases.items():
        by_project={}
        rows=[]
        for p,tag in group.items():
            stem=tag+'/'+p
            target=scope['projects'][p]
            receipt=read(stem+'/audit.json')
            assert (receipt['run'],receipt['project'])==(tag,p)
            entries=receipt['results']
            files={r['file'] for r in entries}
            assert set(target['files'])==files
            assert len(entries)==len(target['entries'])==len({r['entry'] for r in entries})
            assert set(target['entries'])=={r['entry'] for r in entries}
            assert sha(z.read('inputs/'+p+'.json'))==env['sanitized_db_sha256'][p]
            assert [r['file'] for r in read('inputs/'+p+'.json')]==['<experiment>/'+r['file'] for r in entries]
            assert z.read(stem+'/db.sha').split()[0].decode()==target['inputs']['compile_commands.json']
            assert z.read(tag+'/inputs.sha').split()[0].decode() in {sha(z.read('inputs/'+k)) for k in ('scope.json','scope21.json')}
            data=read(stem+'/manifest.json')
            assert data['astBackend']=='clang' and data['language']=='c-cpp'
            commands={r['entryId']:r for r in data['results']}
            assert len(commands)==data['completed']==data['total']==len(entries)
            compressed=read(stem+'/packed.json')
            assert set(compressed)=={r['entry'] for r in entries if 'raw' in r}
            assert receipt['witness']==[f for x in entries for f in x.get('witness',[])]
            strict=receipt['gates']
            if strict is not None:
                checks=read(stem+'/strict.json')
                assert not checks['issues'] and checks['syntax_diagnostics']==0
                assert checks['verified_roots']==len(entries)
                assert checks['conversion_occurrences']==counts(entries)['categories']
                assert strict==(3 if checks['conversion_occurrences'] else 0)
                single=read(stem+'/single.json')
                fingerprints=read(stem+'/hashes.json')
                by_id={r['entry']:r for r in single['results']}
                assert len(by_id)==len(entries)==single['total']
                diffs={r['entry']:r for r in read(stem+'/structure.json')}
                assert single['diff']==len(diffs)==sum(not r['equal'] for r in by_id.values())
            for r in entries:
                key=r['entry']
                unit=commands[key]
                assert unit['status']==r['status'] and unit['sourceFile'].endswith('/'+r['file'])
                assert unit['language']==r['language'] and (unit['exitCode']==0)==('raw' in r)
                if 'raw' not in r:
                    assert r['error']==unit['error']
                    continue
                assert compressed[key]['sha256']==r['raw'] and valid(r['raw'])
                assert unit['output']==key+'.json' and unit['conversionDiagnostics']==r['gaps']
                assert unit['diagnostics']==r['syntax'] and (unit['frontend']['actual']=='native')==r['native']
                if strict is None:
                    continue
                s=by_id[key]
                assert r['bulk']==fingerprints[key]['sha256'] and valid(r['single'])
                assert (r['bulk'],r['single'],r['gaps'])==(s['bulk'],s['single'],s['diagnostics'])
                assert s['equal']==(r['bulk']==r['single'])==(key not in diffs)
                if not s['equal']:
                    d=diffs[key]
                    assert d['bulk']==r['bulk'] and d['single']==r['single']
                    if d['match']:
                        assert not d['changes'] and d['proof'][0]['hash']==d['proof'][1]['hash']==r['equivalent']
                    else:
                        assert r['difference']
                if 'tables' in r:
                    assert r['tables']==s['tables']
                    assert sum(n['length'] for n in r['tables']['tables'].values())==786432
            by_project[p]=dict(counts(entries),run=tag,strict_exit=strict,witnesses=receipt['witness'])
            rows.extend(entries)
        result['phases'][phase]=dict(total=counts(rows),projects=by_project)
        if phase=='final':
            finalrows=rows
    result['languages']={lang:counts([r for r in finalrows if r['language']==lang]) for lang in ('c','cpp')}
    for key in z.namelist():
        if not key.endswith('/targets.json'):
            continue
        report=read(key)
        path=key.removesuffix('/targets.json')
        manifest=read(path+'/manifest.json')
        for category,stat in report['counts'].items():
            rows=[r for r in report['targets'] if r['reason']==category]
            assert stat['units']==len({r['entry'] for r in rows})
            assert stat['lines']==len({(r['file'],r['line']) for r in rows})
            actual=Counter()
            for x in rows:
                actual[x['entry']]+=x['occurrences']
            expected=Counter({r['entryId']:r['conversionDiagnostics'].get(category,0)
                              for r in manifest['results'] if not r['exitCode']})
            assert actual==expected and stat['occurrences']==sum(actual.values())
        result['targets'][path]={k:report[k] for k in ('counts','metadata')}
    result['large_files'] = wide_summary(z)
    result['write_locations'] = write_locations(z)
    for file, key in [('parser-final23.log','parser'),('value-final23.log','engine_selected')]:
        passed,=re.findall(r'(\d+) passing',z.read('logs/'+file).decode())
        assert int(passed)==env['tests'][key]
    assert int(z.read('logs/metadata-final23.code'))==0
    assert not z.read('logs/types-final23.log')
    assert result['phases']['final']['total']['verified_pairs']==len(finalrows)
    assert result['phases']['final']['total']['unresolved_differences']==0
    return result

def write_locations(z):
    def pending(path):
        report=json.loads(z.read(path+'/targets.json'))
        stale=Counter()
        for row in report['targets']:
            if row['reason']=='assignment_location_semantics':
                key=tuple(row[k] for k in ('entry','file','line','operator','name'))
                stale[key]+=row['occurrences']
        return stale
    # These pairs cover the same translation units in each project.
    def files(rows):
        return {(key[1],key[2]) for key in rows}
    total=Counter()
    summary={}
    for a,b in [('probe20/qhull','final23/qhull'),('probe20b/opensubdiv','final23/opensubdiv'),
                ('betaexr/exr','finalexr/exr')]:
        left,right=pending(a),pending(b)
        assert not right-left
        delta=left-right
        total.update(delta)
        summary[a.split('/')[1]]=dict(before=a,after=b,initial=sum(left.values()),remaining=sum(right.values()),
                                          reduction=sum(delta.values()),distinct_lines=len(files(delta)))
    return dict(projects=summary,reduction=sum(total.values()),distinct_lines=len(files(total)))

def wide_summary(z):
    read=lambda s: json.loads(z.read(s))
    files=['internal_dwa.c', 'ImfDwaCompressor.cpp']
    run=read('finalexr/exr/audit.json')
    tables=[r['tables'] for r in run['results'] if 'tables' in r]
    assert len(tables)==2 and tables[0]==tables[1] and len(tables[0]['tables'])==5
    sizes={}
    for tag in ('betaexr','rcexr','finalexr'):
        source=tag+'/exr/'
        manifest=read(source+'manifest.json')
        fp=read(source+'hashes.json')
        packed=read(source+'packed.json')
        sizes[tag]={}
        for name in files:
            unit,=[r for r in manifest['results'] if r['sourceFile'].endswith('/'+name)]
            key=unit['entryId']
            assert fp[key]['bytes']==packed[key]['bytes'] and fp[key]['bytes']>512*1024**2
            assert unit['frontend']['actual']=='cli-fallback'
            sizes[tag][name]=dict(entry=key,normalized=fp[key]['sha256'],bytes=fp[key]['bytes'],
                              locations_ms=unit['timings']['dumpLocationMs'],unit_ms=unit['milliseconds'])
    for name in files:
        for k in ('entry','normalized','bytes'):
            assert len({s[name][k] for s in sizes.values()})==1
    return dict(checks=tables[0],runs=sizes)

if __name__=='__main__':
    files = {}
    for row in (evidence/'SHA256SUMS').read_text().splitlines():
        digest,name=row.split()
        assert name in ('records.zip','results.json')
        assert sha((evidence/name).read_bytes())==digest
        files[name]=digest
    assert len(files)==2
    with ZipFile(evidence/'records.zip') as z:
        actual=summarize(z)
        for src in here.iterdir():
            if src.suffix in {'.sh','.py'} or src.name in ('expect.md','extra.md'):
                assert src.read_bytes()==z.read('replay/'+src.name),src
    assert actual==json.loads((evidence/'results.json').read_bytes())
    print('Checked archive and receipts, no recompilation.')
    for key in ('c','cpp'):
        r=actual['languages'][key]
        print(key, 'roots',r['roots'],'of',r['units'],'partial',r['partial'],'syntax',r['syntax'],
              'paired',r['verified_pairs'],'unresolved',r['unresolved_differences'])
    for group in ('readbacks','paired_readbacks'):
        for key,row in actual[group].items():
            print(key,row['all'])

