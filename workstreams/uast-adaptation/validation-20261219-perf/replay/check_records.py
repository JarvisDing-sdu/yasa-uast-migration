"""Verify the archived links and counts offline. This does not re-execute Clang."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

from summarize import summarize
from feedback.check_evidence import verify_feedback

if not __debug__:
    raise RuntimeError('Assertions must be enabled')
HERE = Path(__file__).resolve().parent
EVIDENCE = HERE.parent / 'evidence'
DEVELOPMENT = 'haru xlsx webp recast geographic spatial taglib zxing flatbuffers bullet'.split()
EXTRA = ['webp','spatial','flatbuffers']
RESERVED = ['opus','benchmark','poco']
SHA = re.compile(r'[a-f0-9]{64}').fullmatch
TRIAGE = ('assignment_location_semantics', 'index_conversion_semantics', 'template_default_binding')


def digest(data):
    return sha256(data).hexdigest()


def summed(rows):
    result = Counter()
    for row in rows:
        result.update(row)
    return result


def by_key(rows,key):
    data = {row[key]:row for row in rows}
    assert len(data) == len(rows)
    return data


def baseline(project):
    return 'dev0' if project in EXTRA else 'before'


def proof(pair):
    a,b=pair
    assert SHA(a['digest']) and a['digest']==b['digest']
    assert a['counts']==b['counts'] and a['counts']
    assert a['addresses'] > 0 and b['addresses'] > 0
    assert set(a['counts']) <= {'CompoundStmt','IntegerLiteral','CXXBoolLiteralExpr'}


def audit_round(load, prefix, inputs, summary):
    manifest=load(prefix+'manifest.json')
    audit=load(prefix+'audit.json')
    test=load(prefix+'strict.json')
    fingerprints=load(prefix+'hashes.json')
    rows=by_key(manifest['results'],'entryId')
    count=len(inputs)
    assert count==len(rows)==manifest['total']==manifest['completed']==summary['entries']==summary['roots']
    assert all(test[key]==count for key in ('expected','selected','completed','reported_exports','verified_roots'))
    assert set(rows)==set(fingerprints)==set(inputs)
    assert manifest['language']=='c-cpp' and manifest['astBackend']=='clang'
    assert count==audit['inputs_verified'] and audit['single_and_bulk']
    assert audit['assertions']==summary['assertions'] and audit['assertions']
    assert len({r['sourceFile'] for r in rows.values()}) == summary['files']
    assert Counter(r['language'] for r in rows.values()) == summary['language']
    assert test['actual_frontends']=={'native':count} and summary['native']==count
    assert test['syntax_diagnostics']==summary['syntax']==0 and not test['issues']
    assert sum(h['bytes'] for h in fingerprints.values())==summary['bytes']
    assert summed(r['conversionDiagnostics'] for r in rows.values())==test['conversion_occurrences']==summary['diagnostics']
    assert sum(summary['diagnostics'].values())==summary['total']
    assert summed(r['timings'] for r in rows.values())==summary['stage_ms_or_units']
    assert Counter(r['status'] for r in rows.values())==test['statuses']
    assert test['statuses'].get('partial_conversion',0)==summary['partial']
    assert summary['strict_exit']==(3 if summary['partial'] else 0)
    for key,row in rows.items():
        assert SHA(key) and row['output']==key+'.json' and row['sourceFile']==inputs[key]['file']
        assert row['exitCode']==row['diagnostics']==0 and row['frontend']['actual']=='native'
        assert row['status']==('partial_conversion' if row['conversionDiagnostics'] else 'no_syntax_errors')
        assert SHA(fingerprints[key]['sha256']) and fingerprints[key]['bytes']>0
    if prefix.endswith('/spatial/'):
        assert sorted(map(len,audit['repeated_file_flags']))==[0,5]
        assert Counter(Counter(r['file'] for r in inputs.values()).values())=={1:30,2:11}
    return rows, fingerprints


def verify_single(load, run, project, rows, hashes):
    data=load(f'review/{run}-single-{project}.json')
    single=by_key(data['results'],'entry')
    assert set(rows)==set(single) and data['total']==len(single)
    for key,record in single.items():
        row=rows[key]
        assert row['sourceFile'].endswith('/'+record['file'])
        assert record['diagnostics']==row['conversionDiagnostics']
        assert SHA(record['single']) and record['bulk']==hashes[key]['sha256']
        assert record['equal']==(record['bulk']==record['single'])
        assert record['pch']==row['timings'].get('expandedPchUnits',0)
    diff={k for k,r in single.items() if not r['equal']}
    assert len(diff)==data['diff']
    order=by_key(load(f'review/{run}-order-{project}.json'),'entry')
    identity=by_key(load(f'review/{run}-identity-{project}.json'),'entry')
    assert set(order)==diff==set(identity)
    special={}
    if any('error' in item for item in identity.values()):
        special=by_key(load(f'review/{run}-supplement-{project}.json'),'entry')
        assert set(special)=={k for k in diff if 'error' in identity[k]}
    for key in diff:
        if key in special:
            item=special[key]
            assert item['file']==single[key]['file']
            if item.get('correction'):
                assert run=='fresh' and item['bulk']!=item['single']
                after=by_key(load(f'review/bound-single-{project}.json')['results'],'entry')
                assert item['correction']['exact']==after[key]['equal']
                if not after[key]['equal']:
                    remaining=by_key(load(f'review/bound-supplement-{project}.json'),'entry')[key]
                    assert remaining['bulk']==remaining['single']==[item['correction']['source']]
            if item['proof']!='source parameter':assert SHA(item['digest'])
            if item['proof']=='different compiler warning':
                assert len(set(item['errors']))==2
                assert all('error:' not in s for s in item['errors'])
            elif item['proof']=='typeAliasDeclId':
                assert item['aliases']>=item['distinctAliases']>0
            else:
                assert run=='fresh' and item['proof']=='source parameter'
            if run!='fresh':assert item['bulk']==item['single']
            continue
        assert identity[key]['originalOrderAndHashes'] and not order[key]['equal']
        proof(identity[key]['proof'])
    return len(diff)


def verify_changes(load, original, updated, project):
    previous,before=original
    current,after=updated
    assert set(before)==set(after)
    changed={key for key in after if before[key]['sha256'] != after[key]['sha256']}
    test=load('review/candidate-delta-'+project+'.json')
    report=by_key(test['data'],'entry')
    assert changed==set(report) and len(changed)==test['changed'] and len(after)==test['total']
    assert test['unexplained']==0
    totals=Counter()
    locations=defaultdict(set)
    for key in after:
        orig=Counter(previous[key]['conversionDiagnostics'])
        new=Counter(current[key]['conversionDiagnostics'])
        assert not (new-orig)
        if key not in changed:
            assert new==orig
            continue
        rec=report[key]
        if rec['equal']:
            assert rec['original']==rec['revised']
        elif rec.get('integerOnly'):
            left,right=rec['withoutIntegerAddresses']
            assert left==right
        else:
            proof(rec['additionalIdentity'])
        assert current[key]['sourceFile'].endswith('/'+rec['file'])
        counts=[rec[k] for k in ('writes','indices','defaults')]
        assert (orig-new)==Counter(dict(zip(TRIAGE,counts)))
        events=rec['events']
        assert sum(bool(e.get('write')) for e in events)==rec['writes']
        assert sum(e['kind'] in ('widening','signed-index') for e in events)==rec['indices']
        assert sum(e.get('sites',0) for e in events)==rec['defaults']
        for e in events:
            if e.get('write') or e['kind'] in ('widening','signed-index'):
                locations[e['kind']].add(e['site'])
        totals.update(orig-new)
    assert totals[TRIAGE[0]]==test['writes'] and totals[TRIAGE[1]]==test['indices']
    return len(changed),totals,locations


def verify_projections(load, env):
    handoff=load('observation/candidate-transfer.json')
    assert len(handoff)==7
    sizes=Counter()
    for row in handoff.values():
        orig,opt=row['analysis'],row['dump']
        assert orig['entry']==opt['entry'] and orig['fingerprint']==opt['fingerprint']
        assert orig['dump']==0 and opt['dump']==1
        assert orig['helper']==opt['helper']==env['helpers']['native-v6/build']
        assert opt['sizes']['constants']==orig['sizes']['constants']
        for key in ['analysis','dump']:
            sizes[key]+=sum(row[key]['sizes'].values())
    assert sizes=={'analysis':127512476,'dump':66210372}
    for name,runs in load('evidence/pch/proof.json').items():
        assert runs['base']==runs['fast'] and runs['base']['0']!=runs['base']['1'],name
        assert runs['candidate']['0']==runs['candidate']['1']
    print('7 matched intermediate transfers',dict(sizes))


def verify_timings(load,records,env):
    cfg=load('formal/inputs.json')
    old,cur=[cfg['versions'][k] for k in ['base','candidate']]
    assert old['driver']==cur['driver'] and old['config']==cur['config'] and old['package']==cur['package']
    assert old['helper']==env['helpers']['native-original/local']
    assert cur['helper']==env['helpers']['native-v6/local']==env['helpers']['native-v6/build']
    assert old['patch']==env['patches']['baseline.patch'] and cur['patch']==env['patches']['candidate.patch']
    assert cfg['projects']==DEVELOPMENT
    for p in DEVELOPMENT:
        for pair,editions in enumerate(cfg['pairs'],1):
            for slot,edition in enumerate(editions,1):
                data=load(f'formal/{p}-{pair}-{slot}-{edition}.json')
                ref=baseline(p) if edition=='base' else 'candidate'
                assert data['reference']==ref
                assert data['db_sha256']==env['db_original_sha256'][p]
                args=data['cmd']
                assert args[args.index('--language')+1]=='c-cpp' and '--dumpAllAST' in args
                assert args[args.index('--workerCount')+1]=='4'
                rows,hashes=records[(ref,p)]
                assert set(data['records'])==set(hashes)
                assert data['diagnostics']==sum(sum(row['conversionDiagnostics'].values()) for row in rows.values())
                assert data['partial']==sum(row['status']=='partial_conversion' for row in rows.values())
                for key,record in data['records'].items():
                    assert SHA(record['sha256']) and record['exact']==(record['sha256']==hashes[key]['sha256'])
                    if record.get('additionalIdentity'):
                        proof(record['additionalIdentity'])
    result=summarize(lambda p:load('formal/'+p))
    assert result==load('formal/summary.json') and result['entries']==5632
    print('80 CLI exports, 5632 checked units, sum of medians',
          *(result['editions'][k]['median_sums']['wall_s'] for k in ('base','candidate')),
          'seconds, %+.2f%% time saved'%result['saved_pct'])


def verify(z,partial=False):
    assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))
    load=lambda path:json.loads(z.read(path))
    result=load('results.json')
    assert result==json.loads((EVIDENCE/'results.json').read_bytes())
    env=result['environment']
    for name,h in env['patches'].items():
        assert digest(z.read('patches/'+name))==h
    if (HERE.parents[1]/'validation-20261219/evidence/records.zip').is_file():
        with ZipFile(HERE.parents[1]/'validation-20261219/evidence/records.zip') as previous:
            assert digest(previous.read('engine.patch'))==env['patches']['baseline.patch']
    files={}
    for p in env['db_original_sha256']:
        cross=load(f'inputs/{p}.ids.json')
        assert cross['redacted_sha256']==digest(z.read('inputs/'+p+'.json'))
        db=load('inputs/'+p+'.json')
        assert len(db)==len(set(cross['ids']))==len(cross['ids'])
        files[p]=dict(zip(cross['ids'],db))
    assert set(result['snapshots'])==set(result['rounds'])
    records={}
    for run,projects in result['rounds'].items():
        assert result['snapshots'][run] in env['patches']
        for p,summary in projects.items():
            assert summary['clang_inputs_sha256']==env['db_original_sha256'][p]
            records[(run,p)]=audit_round(load,run+'/'+p+'/',files[p],summary)
    assert result['snapshots']['heldout']==result['snapshots']['candidate']=='candidate.patch'
    assert z.read('candidate/mapper.sha')==z.read('heldout/mapper.sha')
    rejected=load('rejected/signed/bullet.audit.json')
    assert rejected==result['rejected']['signed/bullet'] and rejected['accepted'] is False
    assert Counter(r['frontend']['actual'] for r in load('rejected/signed/bullet/manifest.json')['results'])==\
        rejected['frontends']=={'native':69,'cli-fallback':28}
    for run,projects,expect in [('candidate',DEVELOPMENT,(704,693,483,87620,16,35)),
                                ('heldout',RESERVED,(369,369,166,25901,8,0))]:
        group=result['rounds'][run]
        assert set(group)==set(projects)
        counts=[sum(r[k] for r in group.values()) for k in ['entries','files','partial','total']]
        functions=sum(len(r['assertions']) for r in group.values())
        diff=sum(verify_single(load,run,p,*records[run,p]) for p in projects)
        assert (*counts,functions,diff)==expect
        rows=[r for p in projects for r in records[run,p][0].values()]
        assert all(not r['conversionDiagnostics'] for r in rows if r['language']=='c')
        print(run,'units/files/partial/conversions/functions/single-hash-differences',*counts,functions,diff)
    revised,changes,locations=0,Counter(),defaultdict(set)
    for p in DEVELOPMENT:
        n,delta,sites=verify_changes(load,records[baseline(p),p],records['candidate',p],p)
        revised+=n
        changes.update(delta)
        for key,items in sites.items():
            locations[key].update(items)
    assert revised==357 and changes==dict(zip(TRIAGE,[749,113,1620]))
    assert {k:len(v) for k,v in locations.items()}=={'matrix':96,'field':1,'map':30,'widening':9,'signed-index':10}
    default=load('review/candidate-defaults.json')
    lines=sorted(item['line'] for item in default['expected'])
    assert len(set(lines))==len(lines)==20
    assert set(by_key(default['results'],'entry'))==set(files['flatbuffers'])
    for row in default['results']:
        assert row['sites']==20*len(row['instances'])
        assert all(sorted(group)==lines for group in row['instances'].values())
    assert sum(r['sites'] for r in default['results'])==default['sites']==1620
    assert sum(r['occurrences'] for r in default['results'])==default['linked']==2824
    assert all(e['equal'] and e['bulk']==e['single'] for e in load('review/candidate-sites.json'))
    print('Changed units',revised,'attributed diagnostic differences',dict(changes))
    verify_projections(load,env)
    verify_feedback(load,records,result,verify_single)
    if not partial:
        verify_timings(load,records,env)


def main():
    for line in (EVIDENCE/'SHA256SUMS').read_text().splitlines():
        value,filename=line.split('  ')
        assert filename in ('records.zip','results.json')
        assert value==digest((EVIDENCE/filename).read_bytes())
    with ZipFile(EVIDENCE/'records.zip') as archive:
        verify(archive)
    print('Archive and recorded summaries verified. Full ASTs are not in the archive.')

if __name__=='__main__':
    main()
