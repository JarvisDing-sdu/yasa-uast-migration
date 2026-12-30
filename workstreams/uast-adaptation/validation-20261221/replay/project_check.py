"""Check manifest identity, conversion warnings, real-source witnesses and array contents."""
from collections import Counter
from pathlib import Path
from readback import catalog, digest, obj, sig
from receipts import experiment, open_archive
from audit_support import indexed


def lookup_tables(old,current,entries,receipts,singles,version):
    earlier=indexed(obj(old/'refs9wide/audit/exr.json')['results'])
    totals=[]
    actors=obj(current/'table-wrappers.json') if version=='r10' else []
    if version=='r10':assert len(actors)==2
    for key,previous in earlier.items():
        if 'tables' not in previous:continue
        marker=previous['tables']
        values=marker['tables']
        assert len(values)==5 and sum(v['length'] for v in values.values())==786432
        name=Path(previous['file']).name
        size=entries[key]['bytes']
        count=0
        if actors:
            item,=[r for r in actors if r['entry']==key]
            assert (item['file'],item['bytes'],item['hash'])==(name,size,entries[key]['sha256'])
            assert item['header']==marker['header'] and set(item['tables'])==set(values)
            for k,v in item['tables'].items():
                assert values[k]==dict(length=v['length'],sha256=v['sha256'])
                assert 0<=v['wrappers']<=v['length']
                count+=v['wrappers']
            assert count==612846
        else:
            assert receipts[key]['tables']==singles[key]['tables']==marker
        totals.append(dict(file=name,bytes=size,values=786432,wrappers=count))
    assert {r['file'] for r in totals}=={'internal_dwa.c','ImfDwaCompressor.cpp'}
    return totals


def project_checks(folder,version):
    assert version in ('r10','r11','r12')
    initial=version=='r10'
    bank=open_archive(folder/'projects.tar.xz')
    old=open_archive(experiment.here/'evidence/projects.tar.xz')
    assert digest(old/'scope.json')==digest(bank/'scope.json')
    scope=obj(bank/'scope.json')['projects']
    code=obj(folder/'engine.json')
    proofs=indexed(obj(bank/'identity.json'))
    used=set()
    rows=[]
    tables=[]
    for name in catalog.projects:
        batch='refs'+version[1:]+('wide' if name=='exr' else '')
        root=bank/batch
        before=old/('refs9wide' if name=='exr' else 'refs9')
        for line in (root/'mapper.sha').read_text().splitlines():
            h,f=line.split()
            assert code[f]==h
        assert (root/'inputs.sha').read_text().split()[0]==digest(bank/'scope.json')
        assert (root/(name+'.db.sha')).read_text().split()[0]==scope[name]['inputs']['compile_commands.json']
        expected=set(scope[name]['entries'])
        failed_table_test=initial and name=='exr'
        manifest=obj(root/name/'manifest.json')
        n=len(expected)
        assert n==len(scope[name]['entries'])==manifest['total']==manifest['completed']==len(manifest['results'])
        assert manifest['language']=='c-cpp' and manifest['astBackend']=='clang'
        assert manifest['coverage']=='compilation_database_entries'
        assert expected=={x['entryId'] for x in manifest['results']}
        packed=obj(root/(name+'.packed.json'))
        fp=obj(root/(name+'.hashes.json'))
        prior=indexed(obj(before/'audit'/(name+'.json'))['results'])
        assert set(packed)==set(fp)==set(prior)==expected
        saved=single=diffs={}
        witnesses=[]
        if not failed_table_test:
            audit=obj(root/'audit'/(name+'.json'))
            assert audit['project']==name and audit['run']==batch
            witnesses=audit['witness']
            assert witnesses and witnesses==obj(before/'audit'/(name+'.json'))['witness']
            saved=indexed(audit['results'])
            paired=obj(bank/'review'/f'{batch}-single-{name}.json')
            single=indexed(paired['results'])
            diffs=indexed(obj(bank/'review'/f'{batch}-structure-{name}.json'))
            assert set(saved)==set(single)==expected
            assert paired['total']==n and paired['diff']==len(diffs)
        else:
            assert not (bank/'review'/f'{batch}-single-{name}.json').exists()
            log=(bank/'logs/single10.log').read_text()
            assert '18 internal_dwa.c' in log and 'AssertionError: dwaCompressorNoOp' in log
        gaps=Counter()
        statuses=Counter()
        frontends=Counter()
        langs=Counter()
        for item in manifest['results']:
            k=item['entryId']
            oldrow=prior[k]
            assert item['language']==oldrow['language'] and item['status']==oldrow['status']
            assert item['sourceFile'].endswith('/'+oldrow['file']) and oldrow['file'] in scope[name]['files']
            assert item['exitCode']==item['diagnostics']==0 and item['output']==k+'.json'
            assert item['conversionDiagnostics']==oldrow['gaps']
            assert bool(oldrow['gaps'])==(item['status']=='partial_conversion')
            assert packed[k]['bytes']==fp[k]['bytes'] and packed[k]['packed']>0
            backend=item['frontend']['actual']
            assert backend in ('native','cli-fallback')
            if backend=='cli-fallback':assert item['frontend']['reason']=='Native contract exceeds the bounded JSON input budget'
            gaps.update(item['conversionDiagnostics'])
            statuses[item['status']]+=1
            frontends[backend]+=1
            langs[item['language']]+=1
            if item['language']=='c':assert not oldrow['gaps']
            if failed_table_test:continue
            r=saved[k]
            assert r['raw']==packed[k]['sha256'] and r['root']=='CompileUnit' and 'difference' not in r
            assert r['native']==(backend=='native')
            assert all(r[t]==oldrow[t] for t in ('language','file','status','root','syntax','gaps'))
            assert single[k]['file']==r['file'] and single[k]['diagnostics']==r['gaps']
            assert single[k]['single']==r['single'] and single[k]['bulk']==r['bulk']==fp[k]['sha256']
            assert single[k]['equal']==(r['single']==r['bulk'])==(k not in diffs)
            if k in diffs:
                evidence=diffs[k]
                assert evidence['match'] and not evidence['changes']
                one,two=evidence['proof']
                assert one==two and one['removed']==0 and not one['occurrences']
                assert r['equivalent']==one['hash'] and one['roles']['typeAliasDeclId']>0
                assert proofs[k]==dict(entry=k,file=r['file'],previous=[r['bulk'],r['single']],
                                       hash=one['hash'],idCount=one['idCount'],roles=one['roles'])
                assert [evidence['bulk'],evidence['single']]==proofs[k]['previous']
                used.add(k)
        report=obj(root/(name+'.out'))
        assert report['verified_roots']==report['reported_exports']==report['expected']==report['selected']==report['completed']==n
        assert report['syntax_diagnostics']==0 and not report['issues']
        assert report['conversion_occurrences']==dict(gaps) and report['statuses']==dict(statuses)
        assert dict(frontends)==report['actual_frontends']
        assert int((root/(name+'.strict.code')).read_text())==(3 if gaps else 0)
        if name=='exr':tables=lookup_tables(old,bank,packed,saved,single,version)
        if not failed_table_test:
            assert audit['gates']==(3 if gaps else 0)
            targets=obj(root/(name+'.targets.json'))
            baseline=obj(before/(name+'.targets.json'))
            assert targets['counts']==baseline['counts']
            for issue,stats in targets['counts'].items():
                hits=[v for v in targets['targets'] if v['reason']==issue]
                assert sum(r['occurrences'] for r in hits)==stats['occurrences']==gaps[issue]
                assert stats['units']==len({r['entry'] for r in hits}) and {r['entry'] for r in hits}<=expected
            if name=='exr':
                actual=[(v['file'],v['line']) for v in targets['targets'] if v['name']=='sampleCount']
                assert sorted(actual)==[('exr/src/lib/OpenEXR/ImfDeepScanLineInputFile.cpp',line) for line in (700,732,2224)]
        rows.append(dict(name=name,units=n,c=langs['c'],cpp=langs['cpp'],verified_singles=len(single),
             syntax=0,partial=statuses['partial_conversion'],diagnostics=sum(gaps.values()),witnesses=len(witnesses),
             alias_pairs=len(diffs),fallback=frontends['cli-fallback'],alias_references=sum(
                 proofs[k]['roles']['typeAliasDeclId'] for k in diffs),bytes=sum(i['bytes'] for i in packed.values())))
    assert used==set(proofs)
    totals={k:sum(row[k] for row in rows) for k in rows[0] if k!='name'}
    assert totals['units']==472 and totals['c']==272 and totals['cpp']==200 and totals['partial']==169
    assert totals['verified_singles']==(337 if initial else 472)
    assert totals['diagnostics']==19727 and totals['alias_pairs']==15 and totals['alias_references']==83
    result=dict(totals=totals,projects=rows,tables=tables)
    if version=='r12':
        from type_impact import tally
        # Keep incomplete runs out of the final coverage denominator.
        first=obj(bank/'incomplete12wide/exr/manifest.json')
        assert first['total']==135 and first['completed']==len(first['results'])==69
        for path in ('mapper.sha','inputs.sha','exr.db.sha'):
            assert digest(bank/'incomplete12wide'/path)==digest(bank/'refs12wide'/path)
        assert int((bank/'logs/wide12-first.code').read_text())==143
        assert 'leptonica/src/partify.c' in (bank/'logs/r12real.log').read_text()
        retry=(bank/'logs/r12retry.log').read_text()
        for part,total in [('leptonica',182),('mesh',16)]:
            assert f'refs12 {part} {total} single vs batch 0 different' in retry
        trial=obj(bank/'partify.json')
        witness=obj(bank/'refs12/leptonica.hashes.json')[trial['key']]
        assert trial['root']=='CompileUnit' and not trial['syntax']
        assert trial['ref']==witness and trial['h']['sha256']==witness['sha256']
        assert any(r['entry']==trial['key'] and r['file'].endswith('/partify.c') for r in
                   obj(bank/'review/refs12-single-leptonica.json')['results'])
        result['interrupted_manifest']=first['completed']
        previous=open_archive(folder.parent/'r11/projects.tar.xz')
        impact={}
        for name in catalog.projects:
            prefix=lambda n:'refs'+n+('wide' if name=='exr' else '')
            impact[name]=tally(obj(bank/'impact'/(name+'.json')),
                  obj(previous/prefix('11')/(name+'.packed.json')),obj(bank/prefix('12')/(name+'.packed.json')))
        result['integer_types']=dict(projects=impact,totals={k:sum(p[k] for p in impact.values())
                                      for k in ('checked','touched','count','annotation_bytes')})
        assert result['integer_types']['totals']['checked']==totals['units']
    if initial:
        interrupted=obj(bank/'refs10quota/exr/manifest.json')
        assert interrupted['total']==135 and interrupted['completed']==len(interrupted['results'])==24
        assert digest(bank/'refs10quota/inputs.sha')==digest(bank/'refs10wide/inputs.sha')
        assert digest(bank/'refs10quota/mapper.sha')==digest(bank/'refs10wide/mapper.sha')
        assert 'Disk quota exceeded' in (bank/'logs/wide10-quota.log').read_text()
        result['interrupted_manifest']=interrupted['completed']
    return result
