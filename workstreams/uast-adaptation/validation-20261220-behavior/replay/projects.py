"""Receipts for actual project exports. The archive contains no third-party sources."""
from collections import Counter
from pathlib import Path
import json,re,sys
from bundle import Pack
from fields import rounds,fields
from recheck import obj,tree_check,read
from reference import here,digest,sha
from versions import tool,recorded
targets={
 'deflate':('libdeflate 1.22','libdeflate_static'),'qhull':('Qhull 8.0.2','user_eg3'),
 'flac':('FLAC 1.4.3','FLAC++'),'glog':('glog 0.7.1','glog'),
 'pugixml':('pugixml 1.14','pugixml-static'),'opensubdiv':('OpenSubdiv 3.6.0','osd_static_cpu'),
 'leptonica':('Leptonica 1.85.0','leptonica'),'exr':('OpenEXR 3.2.4','OpenEXR'),
 'mesh':('meshoptimizer 0.22','meshoptimizer')}
older=here.parents[1]/'validation-20261220/replay'

def bundle(data,dest):
    from compression import zstd
    pack=Pack()
    pack.include(data,data/'dec20/scope21.json')
    pack.add('fields.json',data/'behavior/fields.json')
    for project,old,new in rounds(data):
        for run in [old,new]:
            src=data/run
            for file in ('inputs.sha','mapper.sha'):
                if run+'/'+file not in pack.assets: pack.include(data,src/file)
            pack.include(data,src/project/'manifest.json')
            pack.include(data,src/'audit'/(project+'.json'))
            for suffix in ('packed.json','hashes.json','out','db.sha','strict.code','targets.json','time'):
                pack.include(data,src/(project+'.'+suffix))
            for kind in ('single','structure'):
                pack.include(data,data/'review'/f'{run}-{kind}-{project}.json')
    for file in ('exr/manifest.json','exr.packed.json','mapper.sha','inputs.sha','exr.db.sha','exr.log'):
        pack.include(data,data/'beh9exr'/file)
    for p in list((data/'dec20').glob('*beh9*.log')):
        pack.add('logs/'+p.name,p.read_bytes().replace(str(here.parents[3]).encode(),b'$ROOT'))
    codes=data/'behavior/solo/codes'
    pack.add('solo/codes',codes)
    for i in (1,2,3):
        receipt=zstd.decompress((codes.parent/f'{i}.json.zst').read_bytes())
        # Keep the compiler and flags, without publishing the local checkout path.
        pack.add('solo/'+str(i)+'.json',receipt.replace(str(here.parents[3]).encode(),b'$ROOT'))
    pack.add('expect.md',older/'expect.md')
    pack.save(dest)

def hashes(scope,p,run,root,signature):
    parent=root/run
    assert (parent/'inputs.sha').read_text().split()[0]==digest(root/'dec20/scope21.json')
    lines=[line.split() for line in (parent/'mapper.sha').read_text().splitlines()]
    names={file:h for h,file in lines}
    assert len(names)==len(lines) and names[tool]==recorded
    assert names['src/engine/parser/c-family/clang-uast.ts']
    for file,h in names.items():assert signature[file]==h,(file,p,run)
    assert (parent/(p+'.db.sha')).read_text().split()[0]==scope['inputs']['compile_commands.json']

def by(rows,key='entry'):
    result={r[key]:r for r in rows}
    assert len(result)==len(rows)
    return result

def project(root,p,run,version,scope,metadata):
    hashes(scope,p,run,root,version)
    folder=root/run
    def read_project(suffix):return obj(folder/(p+'.'+suffix))
    audit=obj(folder/'audit'/(p+'.json'))
    assert audit['run']==run and audit['project']==p
    manifest=obj(folder/p/'manifest.json')
    assert manifest['language']=='c-cpp' and manifest['astBackend']=='clang'
    assert manifest['coverage']=='compilation_database_entries'
    db=Path(manifest['compilationDatabase'])
    assert db.parts[-2:]==(p+'-build','compile_commands.json')
    base=db.parents[1]
    mapped=by(manifest['results'],'entryId')
    evidence=by(audit['results'])
    packed=read_project('packed.json')
    normalized=read_project('hashes.json')
    single=obj(root/'review'/f'{run}-single-{p}.json')
    rows=by(single['results'])
    proofs=by(obj(root/'review'/f'{run}-structure-{p}.json'))
    total=len(mapped)
    assert list(mapped)==scope['entries']
    assert total==manifest['total']==manifest['completed']==single['total']==len(scope['files'])
    assert mapped.keys()==evidence.keys()==packed.keys()==normalized.keys()==rows.keys()==metadata.keys()
    assert set(proofs)=={k for k,r in rows.items() if not r['equal']} and single['diff']==len(proofs)
    summary=Counter()
    gaps=Counter()
    statuses=Counter()
    frontends=Counter()
    marks=Counter()
    witness=[]
    used=set()
    tables=[]
    for key,m in mapped.items():
        r=evidence[key]
        chk=rows[key]
        file=Path(m['sourceFile']).relative_to(base).as_posix()
        assert file==r['file']==chk['file'] and file in scope['files'] and file not in used
        used.add(file)
        assert m['language']==r['language'] and (r['language']=='c')==(Path(file).suffix=='.c')
        assert r['root']=='CompileUnit' and r['syntax']==m['diagnostics']==m['exitCode']==0
        assert m['output']==key+'.json'
        assert r['gaps']==m['conversionDiagnostics']==chk['diagnostics']
        assert r['status']==m['status']==('partial_conversion' if r['gaps'] else 'no_syntax_errors')
        assert r['raw']==packed[key]['sha256']==metadata[key]['sha256']
        assert 0<metadata[key]['bytes']==packed[key]['bytes']
        assert r['bulk']==normalized[key]['sha256']==chk['bulk'] and r['single']==chk['single']
        assert chk['equal']==(r['bulk']==r['single']) and r['pch']==chk['pch']
        if key in proofs:
            proof=proofs[key]
            assert proof['match'] and not proof['changes']
            assert proof['file']==file and proof['bulk']==r['bulk'] and proof['single']==r['single']
            before,after=proof['proof']
            assert r['equivalent']==before['hash']==after['hash']
            assert before['removed']==after['removed']==0 and not before['occurrences'] and not after['occurrences']
        if 'witness' in r:
            assert re.fullmatch('[a-f0-9]{64}',r['singleWitnessSHA256'])
            witness+=r['witness']
        if 'tables' in r:
            assert r['tables']==chk['tables'] and p=='exr'
            lengths=[v['length'] for v in r['tables']['tables'].values()]
            assert len(lengths)==5 and sum(lengths)==786432
            tables.append(r['tables'])
        actual=m['frontend']['actual']
        assert m['frontend']['requested']=='auto' and r['native']==(actual=='native')
        if not r['native']:
            assert actual=='cli-fallback' and p=='exr'
            assert m['frontend']['reason']==r['fallback']=='Native contract exceeds the bounded JSON input budget'
        frontends[actual]+=1
        statuses[r['status']]+=1
        gaps.update(r['gaps'])
        assert set(metadata[key]['counts'])<={'clang'+k for k in fields}
        marks.update(metadata[key]['counts'])
        summary[r['language']]+=1
        if r['gaps']:summary[r['language']+'Partial']+=1
    assert witness==audit['witness'] and witness
    if p=='exr':assert len(tables)==2 and tables[0]==tables[1]
    report=read_project('out')
    for what in ['expected','selected','completed','reported_exports','verified_roots']:
        assert report[what]==total
    assert report['statuses']==statuses and report['conversion_occurrences']==gaps
    assert report['actual_frontends']==frontends and report['syntax_diagnostics']==0 and not report['issues']
    code=int((folder/(p+'.strict.code')).read_text())
    assert code==audit['gates']==(3 if gaps else 0)
    triage=read_project('targets.json')
    for reason,counts in triage['counts'].items():
        hits=[t for t in triage['targets'] if t['reason']==reason]
        assert counts['occurrences']==sum(x['occurrences'] for x in hits)==gaps[reason]
        assert counts['lines']==len({(x['file'],x['line']) for x in hits})
        assert counts['units']==len({x['entry'] for x in hits})
    return dict(name=targets[p][0],target=targets[p][1],units=total,c=summary['c'],cpp=summary['cpp'],
          cPartial=summary['cPartial'],cppPartial=summary['cppPartial'],partial=statuses['partial_conversion'],
          native=frontends['native'],cliFallback=frontends['cli-fallback'],syntax=0,
          normalizedEqual=total-len(proofs),bindingChecked=len(proofs),witnesses=witness,
          strictExit=code,occurrences=sum(gaps.values()),gaps=dict(gaps),writeSites=triage['counts'],
          observedKeys=dict(marks),batchSeconds=float((folder/(p+'.time')).read_text()))

def interrupted(root,version,scope):
    hashes(scope['exr'],'exr','beh9exr',root,version)
    interrupted=obj(root/'beh9exr/exr/manifest.json')
    rows=by(interrupted['results'],'entryId')
    assert list(rows)==scope['exr']['entries'] and len(rows)==135
    failed=[k for k,r in rows.items() if r['exitCode']]
    key,=failed
    error=rows[key]
    assert error['status']=='failed' and not error['output'] and '-122' in error['error']
    assert error['sourceFile'].endswith('/ImfDwaCompressor.cpp')
    assert error['error'] in (root/'beh9exr/exr.log').read_text()
    assert obj(root/'beh9exr/exr.packed.json').keys()==set(rows)-{key}
    log=(root/'logs/beh9real-single.log').read_text()
    assert 'leptonica/src/dewarp4.c' in log and 'code: 2' in log and "stderr: ''" in log
    assert (root/'solo/codes').read_text().splitlines()==['1 0','2 0','3 0']
    allrows=obj(root/'beh9real/leptonica/manifest.json')['results']
    before,=[r for r in allrows if r['sourceFile'].endswith('/dewarp4.c')]
    for n in range(1,4):
        doc=obj(root/'solo'/f'{n}.json')
        tree_check(doc,before['sourceFile'])
        assert doc['_meta']['compilerDump']['entryId']==before['entryId']
    return dict(openexr=dict(success=134,total=135,error=error['error'],unit=key),
                leptonica=dict(exit=2,stderr='',unit=before['entryId'],isolatedSuccess=3))

def check(root,behavior):
    raw=obj(root/'dec20/scope21.json')
    assert raw['witness']==digest(root/'expect.md')
    if (older/'expect.md').is_file():assert raw['witness']==digest(older/'expect.md')
    scope=raw['projects']
    metadata=obj(root/'fields.json')
    assert set(scope)==set(metadata)==set(targets)
    a=obj(behavior/'base/run.json')['engine']
    b=obj(behavior/'check9-auto-dev/run.json')['engine']
    stats=Counter()
    added=Counter()
    totals={}
    gaps=Counter()
    for p,old,new in rounds(root):
        previous=project(root,p,old,a,scope[p],metadata[p][old])
        final=project(root,p,new,b,scope[p],metadata[p][new])
        for k in ('units','c','cpp','partial','syntax','gaps','witnesses','writeSites'):
            assert previous[k]==final[k]
        for k in ('units','c','cpp','cPartial','cppPartial','partial','native','cliFallback',
                  'syntax','normalizedEqual','bindingChecked','occurrences'):
            stats[k]+=final[k]
        stats['witnesses']+=len(final['witnesses'])
        stats['strictPass']+=int(final['strictExit']==0)
        final['changedUnits']=0
        for uid,rec in metadata[p][new].items():
            before=metadata[p][old][uid]['counts']
            after=rec['counts']
            assert not Counter(before)-Counter(after)
            if before!=after:final['changedUnits']+=1
        final['addedKeys']=dict(Counter(final['observedKeys'])-Counter(previous['observedKeys']))
        stats['changedUnits']+=final['changedUnits']
        added.update(final['addedKeys'])
        gaps.update(final['gaps'])
        totals[p]=final
    return dict(totals=dict(stats),addedKeys=dict(added),diagnostics=dict(gaps),
                projects=totals,earlierAttempts=interrupted(root,b,scope))

if __name__=='__main__':
    data=Path(sys.argv[1]).resolve()
    bundle(data,here.parent/'evidence/projects.tar.xz')
