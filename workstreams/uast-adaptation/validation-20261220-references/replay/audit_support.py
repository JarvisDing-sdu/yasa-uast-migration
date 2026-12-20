"""Cross-check independently saved CLI trees, project manifests, and previous-program receipts."""
from collections import Counter
from pathlib import Path
from catalog import final,project_folder,projects,modes,root
from recheck import obj,sig
from reference import digest,sha
from compare import identifiers
import dumps,live,numeric

def dump_trials(pack,export,plans,engine):
    assert obj(pack/'code.json')==engine
    result={}
    facts={}
    for mode in modes:
        pairs=locations=0
        for group,items in plans.items():
            for name,item in items.items():
                case=pack/mode/group/name
                worker=export/final(group,mode)/name
                u,=obj(worker/'report/analysis-manifest.json')['units']
                db,=obj(worker/'compile_commands.json')
                entry=identifiers(db)
                tree=worker/'report/units'/u['unitId']/'uast.json'
                bulk=case/'bulk'/(entry+'.json')
                info=obj(case/'checked.json')
                receipt=dumps.check(case/'single.json',bulk,case/'bulk/manifest.json',tree,db['file'],entry,mode)
                assert info['result']==receipt
                assert len(info['commands'])==2
                root_dir=Path(db['directory']).parents[1]
                build_file=root_dir/final(group,mode)/name/'compile_commands.json'
                folder=root_dir/'export8'/mode/group/name
                for command,flag,source,target in zip(info['commands'],['--dumpAST','--dumpAllAST'],
                      [db['file'],db['directory']],['single.json','bulk'],strict=True):
                    options=['--nativeExtractor','off'] if mode=='off' else []
                    assert command==['node','--import','tsx','src/main.ts','--language','c-cpp','--astBackend','clang',
                        '--compileCommands',str(build_file),'--sourcePath',source,*options,flag,'--report',str(folder/target)]
                assert facts.setdefault((group,name),dumps.witness(obj(bulk)))==dumps.witness(obj(bulk))
                locations+=receipt['locations']
                pairs+=1
        result[mode]=dict(pairs=pairs,facts=locations)
    assert result['auto']==result['off']
    return result

def indexed(entries):
    by_key={r['entry']:r for r in entries}
    assert len(by_key)==len(entries)
    return by_key

def project_trials(pack,codes,*,stage='r5'):
    assert stage in ('r5','r9')
    scope=obj(pack/'scope.json')
    results=[]
    for name in projects:
        key=project_folder(name) if stage=='r5' else ('refs9wide' if name=='exr' else 'refs9')
        directory=pack/key
        frozen=scope['projects'][name]
        before=pack/('beh10serial' if name=='exr' else 'beh10real')
        for line in (directory/'mapper.sha').read_text().splitlines():
            h,f=line.split()
            assert codes[stage][f]==h
            if stage=='r5' and ('/parser/' in f or f.startswith('native/')):assert codes['r8'][f]==h
        assert (directory/'inputs.sha').read_text().split()[0]==digest(pack/'scope.json')
        assert (directory/(name+'.db.sha')).read_text().split()[0]==frozen['inputs']['compile_commands.json']
        manifest=obj(directory/name/'manifest.json')
        assert manifest['language']=='c-cpp' and manifest['astBackend']=='clang'
        assert manifest['coverage']=='compilation_database_entries'
        expected=set(frozen['entries'])
        assert len(expected)==len(frozen['entries'])==manifest['total']==manifest['completed']==len(manifest['results'])
        assert expected=={r['entryId'] for r in manifest['results']}
        audit=obj(directory/'audit'/(name+'.json'))
        old=indexed(obj(before/'audit'/(name+'.json'))['results'])
        checked=indexed(audit['results'])
        single=obj(pack/'review'/f'{key}-single-{name}.json')
        sg=indexed(single['results'])
        diffs=indexed(obj(pack/'review'/f'{key}-structure-{name}.json'))
        packed=obj(directory/(name+'.packed.json'))
        fingerprints=obj(directory/(name+'.hashes.json'))
        assert expected==set(packed)==set(fingerprints)==set(sg)==set(old)==set(checked)
        assert len(diffs)==single['diff'] and single['total']==len(expected)
        assert audit['project']==name and audit['run']==key and audit['witness']
        langs,gaps,statuses,frontends=Counter(),Counter(),Counter(),Counter()
        for item in manifest['results']:
            k=item['entryId']
            r=checked[k]
            assert r['file'] in frozen['files'] and item['sourceFile'].endswith('/'+r['file'])
            assert item['output']==k+'.json' and item['exitCode']==item['diagnostics']==r['syntax']==0
            assert r['root']=='CompileUnit' and 'difference' not in r
            assert r['language']==item['language'] and r['status']==item['status']
            assert r['raw']==packed[k]['sha256'] and r['bulk']==fingerprints[k]['sha256']==sg[k]['bulk']
            assert r['single']==sg[k]['single'] and sg[k]['file']==r['file']
            assert r['gaps']==sg[k]['diagnostics']==item['conversionDiagnostics']
            assert bool(r['gaps'])==(r['status']=='partial_conversion')
            assert r['native']==(item['frontend']['actual']=='native')
            if not r['native']:assert item['frontend']['actual']=='cli-fallback'
            assert all(r[k1]==old[k][k1] for k1 in ['language','file','status','root','syntax','gaps'])
            if r['language']=='c':assert not r['gaps']
            if k in diffs:
                proof=diffs[k]
                assert r['bulk']!=r['single'] and proof['match'] and not proof['changes']
                assert proof['bulk']==r['bulk'] and proof['single']==r['single']
                a,b=proof['proof']
                assert a['hash']==b['hash']==r['equivalent']
            else:assert r['bulk']==r['single']
            langs[item['language']]+=1
            statuses[item['status']]+=1
            frontends[item['frontend']['actual']]+=1
            gaps.update(item['conversionDiagnostics'])
        report=obj(directory/(name+'.out'))
        assert report['verified_roots']==report['reported_exports']==report['expected']==len(expected)
        assert report['syntax_diagnostics']==0 and not report['issues']
        assert report['conversion_occurrences']==dict(gaps) and report['statuses']==dict(statuses)
        assert dict(frontends)==report['actual_frontends']
        assert audit['gates']==int((directory/(name+'.strict.code')).read_text())==(3 if gaps else 0)
        previous=obj(before/(name+'.out'))
        assert report['conversion_occurrences']==previous['conversion_occurrences']
        targets=obj(directory/(name+'.targets.json'))
        previous_targets=obj(before/(name+'.targets.json'))
        assert targets['counts']==previous_targets['counts']
        for reason,counts in targets['counts'].items():
            rows=[r for r in targets['targets'] if r['reason']==reason]
            assert sum(r['occurrences'] for r in rows)==counts['occurrences']==gaps[reason]
            assert counts['units']==len({r['entry'] for r in rows}) and {r['entry'] for r in rows}<=expected
        results.append(dict(project=name,c=langs['c'],cpp=langs['cpp'],units=len(expected),
           partial=statuses['partial_conversion'],syntax=0,strict=audit['gates']==0,
           conversion=sum(gaps.values()),fallback=frontends['cli-fallback'],witnesses=len(audit['witness']),
           reviewed=len(diffs),pending={k:v for k,v in targets['counts'].items() if v['occurrences']}))
    totals={k:sum(r[k] for r in results) for k in ('units','c','cpp','syntax','conversion','partial','fallback','reviewed','witnesses','strict')}
    if stage=='r9':
        failed=obj(pack/'refs9quota/exr/manifest.json')
        assert failed['total']==failed['completed']==len(failed['results'])==135
        assert {r['entryId'] for r in failed['results']}==set(scope['projects']['exr']['entries'])
        problem,=[item for item in failed['results'] if item['exitCode']!=0]
        assert problem['exitCode']==2 and Path(problem['sourceFile']).name=='ImfDwaCompressor.cpp'
        assert '-122, write' in (pack/'refs9quota/exr.log').read_text()
        assert (pack/'refs9quota/mapper.sha').read_text()==(pack/'refs9wide/mapper.sha').read_text()
        assert (pack/'refs9quota/inputs.sha').read_text()==(pack/'refs9wide/inputs.sha').read_text()
        return dict(projects=results,totals=totals,
            excluded_attempt=dict(target='exr',failed=1,completed=135,entry=problem['entryId']))
    incomplete=obj(pack/'refs1wide/exr/manifest.json')
    assert incomplete['completed']==len(incomplete['results'])<incomplete['total']
    assert {r['entryId'] for r in incomplete['results']}<=set(scope['projects']['exr']['entries'])
    assert all(r['exitCode']==0 for r in incomplete['results'])
    assert obj(pack/'attempts.json')[1]['exit']==143
    return dict(projects=results,totals=totals,interrupted=incomplete['completed'])

def regression_trials(pack,engine,*,edition='8'):
    assert edition in ('8','9')
    for path,h in obj(pack/'dependencies.json').items():
        assert digest(root.parent/path)==h
    assert obj(pack/'executables.json')['extractor']==engine['native/clang-extractor/build/yasa-clang-extractor']
    jobs=list(live.generate())
    compilers=0
    for offset in range(0,len(jobs),15):
        batch=obj(pack/'regression'/('batch-%03d.json'%offset))
        assert batch['engine']==sig(engine) and batch['observer']==digest(numeric.here/'observe.cjs')
        rows=batch['passes']['auto']
        assert rows==batch['passes']['off']
        for record,(group,name,files,item) in zip(rows,jobs[offset:offset+15],strict=True):
            assert (group,name)==(record['group'],record['case'])
            assert record['sources']=={k:sha(v.encode()) for k,v in files.items()}
            trials=record['compilers']
            assert len(trials)==3 and len({t['output'] for t in trials})==1
            if group=='units':
                assert [(t['cc'],t['cxx'],t['opt']) for t in trials]==[
                    ('clang','clang++','-O0'),('clang','clang++','-O2'),('gcc','g++','-O2')]
            else:
                assert [t['compiler'] for t in trials] in [['clang','clang','gcc'],['clang++','clang++','g++']]
                assert all(opt in t['flags'] for opt,t in zip(('-O0','-O2','-O2'),trials,strict=True))
            events=[(int(k),v) for k,v in (line.split() for line in trials[0]['output'].splitlines())]
            if 'values' in record:
                assert record['control'] is True
                values=[[k,int(v)] for k,v in events if v not in ('A','B','_')]
                assert values==record['values']
            if 'markers' in record:
                markers=[(k,v) for k,v in events if v in ('A','B','_')]
                assert ''.join(v for _,v in markers)==record['markers']==item['expected']
                assert [k for k,_ in markers]==item['sites']
            compilers+=len(trials)*2
    assert len(jobs)==303 and compilers==1818
    counts={}
    for name in ('parser'+edition,'analyzer'+edition):
        assert int((pack/'logs'/(name+'.code')).read_text())==0
        logged=(pack/'logs'/(name+'.log')).read_text()
        assert ' failing' not in logged and ' pending' not in logged
        line,=[l for l in logged.splitlines() if ' passing' in l]
        counts[name]=int(line.split()[0])
    assert 'tsc --noEmit' in (pack/'logs'/('types'+edition+'.log')).read_text()
    if edition=='9':
        for name in ('types9','regression9'):
            assert int((pack/'logs'/(name+'.code')).read_text())==0
    return dict(programs=len(jobs),executions=compilers,tests=counts)
