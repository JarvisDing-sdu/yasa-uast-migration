"""Verify the archived measurements offline. Never invoke an archived program."""
from io import BytesIO, StringIO
from pathlib import Path
import argparse,csv,json,re,subprocess,sys
from catalog import base_engine,integration,base,first,cases,final,suites,multi,evidence,here,root
from bundle import open_archive
from recheck import obj,sig
from reference import sha,digest
from audit_trials import stage_data
from audit_support import dump_trials,project_trials,regression_trials
from examples import render
from test_controls import run as negative_controls

def aggregates(rows):
    wrong=sum(len(v['wrong']) for v in rows)
    sites=sum(len(v['expected']) for v in rows)
    return dict(programs=len(rows),sites=sites,matched=sites-wrong,wrong=wrong,
                unresolved=sum(v['unresolved'] for v in rows),
                all_matched=sum(not v['wrong'] for v in rows),
                complete=sum(v['status']=='complete' for v in rows),
                complete_wrong=sum(v['status']=='complete' and bool(v['wrong']) for v in rows))

def records_for(runs,plans,groups,run_ids,lang=None):
    return [runs[run_ids[g]][n] for g in groups for n,item in plans[g].items() if lang is None or item['lang']==lang]

def results(plans,runs):
    strata={
        'fixed-development':[g for g in suites if g not in multi and g!='reserve'],
        'fixed-transfer':['reserve'],
        'fixed-all':[g for g in suites if g not in multi],
        'two-input':[g for g in suites if g in multi],
        'all':list(suites)}
    final_ids={g:final(g,'auto') for g in suites}
    summary={}
    for label,groups in strata.items():
        summary[label]={}
        for lang in (None,'c','cpp'):
            summary[label][lang or 'both']={k:aggregates(records_for(runs,plans,groups,r,lang))
                    for k,r in [('before',base),('after',final_ids)]}
    return summary

def row_file(plans,runs):
    out=StringIO()
    writer=csv.writer(out,lineterminator='\n')
    writer.writerow(['batch','program','language','scope','line','expected','base','first_run','first_value','final_auto',
                     'final_off','base_status','final_status','base_match','final_match'])
    as_text=lambda v:'null' if v is None else json.dumps(v,separators=(',',':'))
    for group,items in plans.items():
        for name,item in items.items():
            b,t,a,f=[runs[r][name] for r in (base[group],first[group],final(group,'auto'),final(group,'off'))]
            for i,(line,expected) in enumerate(item['expected']):
                assert all(x['actual'][i][0]==line for x in (b,t,a,f))
                scope='two-input' if group in multi else 'fixed-transfer' if group=='reserve' else 'fixed-development'
                writer.writerow([group,name,item['lang'],scope,line,as_text(expected),as_text(b['actual'][i][1]),
                  first[group],*(as_text(r['actual'][i][1]) for r in (t,a,f)),b['status'],a['status'],
                  int(line not in b['wrong']),int(line not in a['wrong'])])
    return out.getvalue().encode()

def file_hashes(pack,codes):
    # The patch's source paths must be exactly those changed in the worker
    # receipt. With --engine we also check the actual postimages below.
    receipt={}
    for tag,files in codes.items():
        if tag=='base':continue
        patch=pack/(tag+'.patch')
        assert patch.exists()
        changed={k for k,h in files.items() if h!=codes['base'].get(k)}
        diff_names=set(re.findall(r'^\+\+\+ b/(src/[^\s]+)$',patch.read_text(),re.M))
        assert diff_names==changed and set(codes['base'])<=set(files)
        receipt[tag]=digest(patch)
    return receipt

def check_sources(engine,pack,codes):
    def git(*args,stdin=None):
        return subprocess.check_output(['git','-C',str(engine),*args],input=stdin)
    # Hash every versioned TypeScript input at the frozen Git revision.
    names={}
    for entry in git('ls-tree','-rz',base_engine,'--','src').split(b'\0'):
        if not entry.endswith(b'.ts'):continue
        header,path=entry.split(b'\t',1)
        mode,kind,oid=header.split()
        assert kind==b'blob' and mode in (b'100644',b'100755')
        names[path.decode()]=oid
    assert set(names)=={n for n in codes['base'] if n.startswith('src/')}
    contents=BytesIO(git('cat-file','--batch',stdin=b''.join(oid+b'\n' for oid in names.values())))
    for path,oid in names.items():
        delivered,kind,length=contents.readline().split()
        assert delivered==oid and kind==b'blob'
        assert sha(contents.read(int(length)))==codes['base'][path],path
        assert contents.read(1)==b'\n'
    assert not contents.read()
    # Only known Engine paths are eligible for in-memory reconstruction.
    native='native/clang-extractor/build/yasa-clang-extractor'
    current={p.relative_to(engine).as_posix():digest(p) for p in (engine/'src').rglob('*.ts')}
    latest='r8'
    snap=root/'opensubdiv/evidence'
    if (snap/'engine.json').exists():
        followup=obj(snap/'engine.json')
        assert set(followup)==set(codes['r8'])
        if current=={p:h for p,h in followup.items() if p!=native}:
            latest='r9'
            codes={**codes,'r9':followup}
    modified=set(codes['r8'])-set(codes['base'])
    assert modified=={'src/engine/analyzer/c-family/c/storage-location.ts'}
    paths={k for k,h in codes['base'].items() if any(c[k]!=h for c in codes.values())}
    paths.update(['test/c-family/parser/test-clang-uast.ts','test/c-family/analyzer/test-c-expression-semantics.ts'])
    baseline={f:git('show',base_engine+':'+f) for f in paths}
    assert all(sha(b)==codes['base'][f] for f,b in baseline.items() if f.startswith('src/'))
    for tag in codes:
        if tag=='base':continue
        patch=(snap/'changes.patch' if tag=='r9' else pack/(tag+'.patch')).read_text()
        contents=dict(baseline)
        for block in patch.split('diff --git ')[1:]:
            lines=block.splitlines(keepends=True)
            name=lines[0].split()[1][2:]
            assert name in paths|modified
            old=baseline.get(name,b'').decode().splitlines(keepends=True)
            new=[]
            start=0
            in_diff=False
            for line in lines[1:]:
                if line.startswith('@@ '):
                    match=re.match(r'^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@',line)
                    assert match
                    before=max(0,int(match.group(1))-1)
                    assert start<=before<=len(old)
                    new.extend(old[start:before])
                    start=before
                    assert len(new)==int(match.group(2))-1
                    in_diff=True
                    continue
                if not in_diff:continue
                if line[0] in ' -':
                    assert old[start]==line[1:],(tag,name,start)
                    start+=1
                if line[0] in ' +':new.append(line[1:])
                assert line[0] in ' +-'
            new.extend(old[start:])
            contents[name]=''.join(new).encode()
        for name,value in contents.items():
            if name.startswith('src/'):assert sha(value)==codes[tag][name],(tag,name)
            if tag==latest:assert (engine/name).read_bytes()==value,name
    recorded={p:h for p,h in codes[latest].items() if p!=native}
    assert current==recorded, 'current Engine .ts files differ from verified snapshots'
    assert all(c[native]==codes['base'][native] for c in codes.values())
    print(latest,len(names),'baseline and',len(current),'local TypeScript files,',len(codes)-1,'overlays and final test files verified')
    if (engine/native).is_file():
        print('local native extractor matches archived binary digest:', digest(engine/native)==codes['r8'][native])
    else:
        print('no local native extractor to compare')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--engine',type=Path,help='also compare local Engine files and reconstruct patches from the old revision')
    p.add_argument('--write',action='store_true',help='regenerate summary, CSV, viewer, and checksums after raw verification')
    args=p.parse_args()
    if not __debug__:raise RuntimeError('requires Python assertions')
    if sys.version_info<(3,12):raise RuntimeError('Python 3.12 or later required')
    # --write may replace computed views, but never re-baselines the five
    # immutable inputs. Validate these before even opening a raw archive.
    inputs={'development.tar.xz','final.tar.xz','dumps.tar.xz','projects.tar.xz','regression.tar.xz'}
    derived={'cases.csv','summary.json','sources.json'}
    checks=(evidence/'SHA256SUMS').read_text().splitlines()
    names={s.split()[1] for s in checks}
    assert names==inputs|derived and len(checks)==len(names)
    found={p.name for p in evidence.iterdir() if p.name!='SHA256SUMS'}
    assert inputs<=found<=names
    for line in checks:
        h,name=line.split()
        if args.write and name in derived:continue
        assert digest(evidence/name)==h,name
    unpack=lambda name:open_archive(evidence/(name+'.tar.xz'))
    dev=unpack('development')
    post=unpack('final')
    assert obj(dev/'base.json')=={'engine':base_engine,'integration':integration}
    plans,runs,codes,pairs=stage_data(dev,post)
    rejected=negative_controls(post)
    patch_hashes=file_hashes(dev,codes)
    if args.engine:check_sources(args.engine.resolve(),dev,codes)
    metrics=results(plans,runs)
    timeline={run:dict(stage=s,group=g,**aggregates(list(runs[run].values()))) for s,run,g in cases()}
    extras=regression_trials(unpack('regression'),codes['r8'])
    measured=project_trials(unpack('projects'),codes)
    trees=dump_trials(unpack('dumps'),post,plans,codes['r8'])
    summary=dict(baseline=base_engine,integration=integration,source_versions={v:sig(c) for v,c in codes.items()},
       patches=patch_hashes,toolchain=obj(post/'final-control/toolchain.json'),
       strata=metrics,batches=timeline,control_pairs=pairs,rejected_controls=rejected,dumps=trees,real=measured,legacy=extras)
    viewer=render(dev,plans,runs,metrics)
    if args.write:(root/'examples.html').write_bytes(viewer)
    else:assert (root/'examples.html').read_bytes()==viewer,'examples.html'
    files=[here,root.parent/'validation-20261220-behavior/replay']
    support={p.relative_to(root.parent).as_posix():digest(p)
             for folder in files for p in sorted(folder.iterdir())
             if p.suffix in ('.py','.cjs') or p==here/'examples.template.html'}
    support[(root/'examples.html').relative_to(root.parent).as_posix()]=sha(viewer)
    outputs={'summary.json':(json.dumps(summary,ensure_ascii=False,indent=2)+'\n').encode(),
             'cases.csv':row_file(plans,runs),
             'sources.json':(json.dumps(support,ensure_ascii=False,indent=2)+'\n').encode()}
    for name,b in outputs.items():
        f=evidence/name
        if args.write:f.write_bytes(b)
        else:assert f.read_bytes()==b,name
    if args.write:
        hashes=''.join(f'{digest(f)}  {f.name}\n' for f in sorted(evidence.iterdir()) if f.name!='SHA256SUMS')
        (evidence/'SHA256SUMS').write_text(hashes)
    for name,group in metrics.items():
        b=group['both']['before']
        a=group['both']['after']
        print(name,a['programs'],'programs',b['matched'],'to',a['matched'],'of',a['sites'])
    print('controls',pairs,'rejected invalid records',rejected,'dumps',trees)
    print('projects',measured['totals'])
    print('prior suite and unit tests',extras)
    print('verified')
if __name__=='__main__':main()
