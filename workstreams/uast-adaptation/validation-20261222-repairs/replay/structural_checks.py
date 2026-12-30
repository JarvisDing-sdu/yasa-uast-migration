"""Compare the two versions by source coordinates, never by overlapping counts."""
from collections import Counter, defaultdict
from pathlib import Path

from benchmark import PRIOR, PLAN, BEFORE, AFTER, scope, sig, digest, obj, read_headers, census
from audit_projects import compressed, verify_reference
from header_report import variant
from export import command


def header_sites(row):
    expected = {(f,line,name) for f,line,begin,end,name in row['clang']}
    actual = set(map(tuple,row['uast']))
    lines = lambda s: {(f,line) for f,line,_ in s}
    return lines(expected), lines(expected & actual), expected-actual


def compare_inputs(base, old):
    meta, entries = scope.verify(base)
    name = meta['name']
    prior = obj(old/'scope.json')
    assert prior['engine']==BEFORE and prior['lines']==meta['lines']
    assert prior['plan']==meta['plan'] and prior['language']==meta['language']
    assert set(meta['files'])==set(prior['files'])
    previous = scope.by_id(obj(old/'target.json'))
    def index(info, data):
        root = info['root']
        return {str(Path(item['file']).relative_to(root)):(k,[s.replace(root,'<build>') for s in item['arguments']],
            item['directory'].replace(root,'<build>')) for k,item in data.items()}
    a,b = index(prior,previous),index(meta,entries)
    assert set(a)==set(b)==set(meta['lines'])
    assert all(a[f][1:]==b[f][1:] for f in a)
    changed = sorted(k for k,v in meta['files'].items() if prior['files'][k]!=v)
    return meta, entries, {b[f][0]:a[f][0] for f in a}, changed


def units(bank, old, prior_headers, name):
    base = bank/name
    meta, entries, previous_id, changed = compare_inputs(base, old/name)
    root = Path(meta['root'])
    manifest = obj(base/'manifest.json')
    evidence = obj(base/'export.json')
    summary = obj(base/'check.json')
    query = evidence['command']
    target = Path(manifest['compilationDatabase'])
    assert target.parts[-3:]==('receipts',name,'target.json')
    assert query==command(target,root,target.parents[2]/'batch'/name,'--dumpAllAST',int(query[query.index('--workerCount')+1]))
    assert evidence['engine']==AFTER and evidence['scope']==digest(base/'scope.json')
    assert not evidence['exit'] and not summary['issues']
    assert manifest['astBackend']=='clang' and manifest['language']=='c-cpp'
    assert manifest['sourcePath']==str(root) and manifest['coverage']=='compilation_database_entries'
    assert len(entries)==manifest['completed']==manifest['total']==len(manifest['results'])==summary['reported_exports']
    rows = {r['entryId']:r for r in manifest['results']}
    assert Counter(r['status'] for r in rows.values())==summary['statuses']
    trees = obj(base/'check-trees.json')
    singles = obj(base/'single-trees.json')
    details = obj(base/'identities.json')
    main = compressed(base/'census.json.zst')
    headers = compressed(base/'headers.json.zst')
    assert set(entries)==set(rows)==set(trees)==set(evidence['outputs'])==set(singles)==set(main)==set(headers)
    assert set(details)=={k for k,v in singles.items() if not v['same']}
    earlier = {r['entryId']:r for r in obj(old/name/'manifest.json')['results']}
    prior = old/name/'compat' if name=='jolt' else old/name
    old_main = compressed(prior/'census.json.zst')
    old_headers = compressed(prior_headers/(variant(name)+'.json.zst'))
    assert set(earlier)==set(previous_id.values())==set(old_main)==set(old_headers)
    assert all((r['status']=='failed')==(name=='jolt') for r in earlier.values())
    group = defaultdict(lambda:Counter())
    counts = Counter()
    cases, missing, locations = [], [], []
    for k,row in rows.items():
        source, item = row['sourceFile'], entries[k]
        f = str(Path(source).relative_to(root))
        lang = row['language']
        assert source==item['file'] and lang==('c' if f.endswith('.c') else 'cpp')
        t, run = trees[k], singles[k]
        assert row['exitCode']==run['exit']==0 and run['engine']==AFTER and run['entryId']==k
        assert run['command']==command(target,source,run['command'][-1],'--dumpAST')
        assert row['output']==k+'.json' and evidence['outputs'][k][:2]==[t['bytes'],t['rawSHA']] and t['bytes']>0
        assert t['root']==run['tree']['root']=='CompileUnit'
        assert row['frontend']==t['frontend'] and row['conversionDiagnostics']==t['unsupported']
        assert row['frontend']['actual']=='native'
        assert row['diagnostics']==t['syntax']==run['tree']['syntax']
        assert run['tree']['frontend']['actual']==t['frontend']['actual']
        assert run['same']==(t['normal']==run['tree']['normal'])
        assert row['status']==('partial_conversion' if t['unsupported'] else 'no_syntax_errors') and not t['syntax']
        counts.update(t['unsupported'])
        ref,seen = verify_reference(base,k,item,row,t,main[k],obj(bank/'reader.json')['binary'])
        assert main[k]['sourceSHA']==meta['files'][f]
        prior_key = previous_id[k]
        old_row, original = earlier[prior_key],old_main[prior_key]
        assert original['clang']==main[k]['clang']
        original_seen = ref & set(map(tuple,original['uast']))
        matched = ref & seen
        missing.extend(dict(project=name,file=f,kind=kind,line=line,detail=value)
                       for kind,line,value in sorted(ref-seen))
        for kind in census.KEYS:
            group[lang,kind].update(reference=sum(x[0]==kind for x in ref),
                matched=sum(x[0]==kind for x in matched))
        cur, prev = headers[k],old_headers[prior_key]
        assert cur['tree']==t['rawSHA'] and cur['binary']==obj(bank/'header-reader.json')['binary']
        assert cur['log']['command']==sig(read_headers.command(item))
        assert cur['log']['compiler']==cur['log']['reader']==0
        assert cur['clang']==prev['clang']
        assert cur['uast']==[list(x) for x in sorted(set(map(tuple,cur['uast'])))]
        for path,line,_ in cur['uast']:
            assert path in meta['files'] and path not in meta['lines'] and line>0
        expected, present, name_misses = header_sites(cur)
        _, was, old_missing = header_sites(prev)
        old_mark = None if name=='jolt' else was
        for path,line in expected:
            loc = path,line
            group[path,line].update(appearances=1,matched=int(loc in present),
                previously=int(old_mark is not None and loc in was),
                gained=int(old_mark is not None and loc in present and loc not in was),
                lost=int(old_mark is not None and loc in was and loc not in present))
        strict = 'same'
        same_order = same_names = same_main = same_headers = True
        if not run['same']:
            d = details[k]
            assert d['batch']==t['rawSHA'] and d['single']==run['tree']['rawSHA']
            strict = d['classification']
            assert d['batchHeaders']==sig(cur['uast'])
            same_headers = d['batchHeaders']==d['singleHeaders']
            same_order = d['supplement']['ordered']
            same_names = d['supplement']['sameMultiset']
            same_main = {tuple(x) for x in d['supplement']['singleSites']}==seen
        cases.append(dict(project=name,language=lang,file=f,lines=meta['lines'][f],
            oldStatus=old_row['status'],status=row['status'],root=t['root'],syntax=t['syntax'],
            warnings=sum(t['warnings'].values()),backend=t['frontend']['actual'],
            batchPch=bool(row['timings'].get('expandedPchUnits')),
            occurrences=sum(t['unsupported'].values()),categories=t['unsupported'],
            mainExpected=len(ref),mainFound=len(matched),mainLost=len(original_seen-matched) if name!='jolt' else None,
            headerExpected=len(expected),headerFound=len(present),unmatchedNames=len(name_misses),
            oldUnmatchedNames=None if name=='jolt' else len(old_missing),
            nameLost=None if name=='jolt' else len(name_misses-old_missing),
            nameRecovered=None if name=='jolt' else len(old_missing-name_misses),
            oldFound=None if name=='jolt' else len(was),gained=None if name=='jolt' else len(present-was),
            lost=None if name=='jolt' else len(was-present),
            strict=strict,sameOrder=same_order,sameSymbols=same_names,sameMain=same_main,sameHeaders=same_headers,
            sameGaps=t['unsupported']==run['tree']['unsupported'],batch=t['rawSHA'],single=run['tree']['rawSHA'],entryId=k))
    assert counts==summary['conversion_occurrences']
    ops = {}
    for (file,key), totals in sorted(group.items()):
        if isinstance(key,int):
            if name=='jolt':
                totals = dict(totals,previously=None,gained=None,lost=None)
            locations.append(dict(project=name,file=file,line=key,**totals))
        else:
            ops.setdefault(file,{})[key]=dict(totals)
    return cases,locations,missing,ops,changed


def summarize(rows):
    state = Counter(r['status'] for r in rows)
    sources = Counter(r['oldStatus'] for r in rows)
    assert state['no_syntax_errors']+state['partial_conversion']==len(rows)
    by_kind = Counter()
    for r in rows:
        by_kind.update(r['categories'])
    stats = ('lines','syntax','warnings','occurrences','mainExpected','mainFound','mainLost',
             'headerExpected','headerFound','unmatchedNames','oldUnmatchedNames','nameLost','nameRecovered',
             'oldFound','gained','lost')
    totals = {k:sum(r[k] or 0 for r in rows) for k in stats}
    for field in ('gained','lost','oldFound','mainLost','oldUnmatchedNames','nameLost','nameRecovered'):
        if all(r[field] is None for r in rows):
            totals[field]=None
    checks = ('sameMain','sameHeaders','sameGaps','sameOrder','sameSymbols')
    return dict(units=len(rows),previous=dict(sources),exports=dict(state),
        backend=dict(Counter(r['backend'] for r in rows)),**totals,
        primaryUnits=sum(bool(r['mainExpected']) for r in rows),
        headerUnits=sum(bool(r['headerExpected']) for r in rows),
        gainedUnits=sum(bool(r['gained']) for r in rows),lostUnits=sum(bool(r['lost']) for r in rows),
        newPartial=sum(r['oldStatus']=='no_syntax_errors' and r['status']=='partial_conversion' for r in rows),
        diagnostics=dict(by_kind.most_common()),strict=dict(Counter(r['strict'] for r in rows)),
        strictByBatchPch={key:dict(Counter(r['strict'] for r in rows if r['batchPch']==flag))
                          for key,flag in [('used',True),('unused',False)]},
        compared={k:sum(r[k] for r in rows) for k in checks})


def rebuild(bank, old, prior_headers):
    for label,source in [('reader.json','clang_sites.cpp'),('header-reader.json','header_bodies.cpp')]:
        assert obj(bank/label)['source']==digest(PRIOR/source)
    rows, lines, misses = [], [], []
    projects, diff = {}, {}
    groups = defaultdict(Counter)
    for name in PLAN:
        info, positions, missing, ops, changed = units(bank,old,prior_headers,name)
        projects[name]=summarize(info)
        if changed:
            diff[name]=changed
        for language, counts in ops.items():
            for k, v in counts.items():
                groups[language,k].update(v)
        rows.extend(info)
        lines.extend(positions)
        misses.extend(missing)
    assert len({(r['project'],r['file']) for r in rows})==len(rows)
    assert len({(r['project'],r['file'],r['line']) for r in lines})==len(lines)
    stats = summarize(rows)
    assert stats['headerExpected']==sum(r['appearances'] for r in lines)
    assert stats['headerFound']==sum(r['matched'] for r in lines)
    assert stats['mainExpected']-stats['mainFound']==len(misses)
    gained = [r for r in lines if r['gained']]
    stats['positions'] = dict(checked=len(lines), everyTime=sum(p['appearances']==p['matched'] for p in lines),
        gained=len(gained), lost=sum(bool(p['lost']) for p in lines),
        previouslyNeverFound=sum(p['previously']==0 for p in gained),
        affectedFiles=len({(r['project'],r['file']) for r in gained}))
    stats['sameFive'] = summarize([r for r in rows if r['project']!='jolt'])
    paired = stats['sameFive']
    assert paired['headerFound']-paired['oldFound']==paired['gained']-paired['lost']
    assert paired['oldUnmatchedNames']-paired['unmatchedNames']==paired['nameRecovered']-paired['nameLost']
    stats['snapshotFiles'] = sum(len(obj(bank/n/'scope.json')['files']) for n in PLAN)
    stats['newlyFlagged'] = [dict(project=r['project'],file=r['file'],recovered=r['gained'],diagnostics=r['categories'])
                             for r in sorted(rows,key=lambda r:(r['project'],r['file']))
                             if r['oldStatus']=='no_syntax_errors' and r['status']=='partial_conversion']
    stats['byLanguage'] = {lang:dict(**summarize([r for r in rows if r['language']==lang]),
                                   facts={kind:dict(groups[lang,kind]) for kind in census.KEYS})
                           for lang in ('c','cpp')}
    stats['projects']=projects
    stats['rebuildChanges']=diff
    return stats,sorted(rows,key=lambda r:(r['project'],r['file'])),sorted(lines,key=lambda r:(r['project'],r['file'],r['line'])),misses
