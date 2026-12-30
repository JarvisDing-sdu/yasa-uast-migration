"""Package and reconstruct the post-location-fix runs, keeping the earlier evidence intact."""
from collections import ChainMap
from pathlib import Path
import re,sys
from bundle import Pack,open_archive,ArchivePath
from recheck import obj,groups,numeric_groups,run_check,sig,summary,auto,cli,baseline
from reference import digest,here
from versions import overlay
import anchors,control,headers,supplement,visits

folder=here.parent/'evidence'
latest=control.names(10)
tests=('be-analyzer10','be-parser10-outer','be-parser10','be-ref10',
       'be-spawn10-outer','be-spawn10','origin-before','origin-after')

def package(work):
    pack=Pack()
    for n in ('versions.json','changes.patch','versions.log',*[overlay(i) for i in range(11)]):
        pack.include(work,work/'v10'/n)
    pack.include(work,work/'numeric-prev.py')
    for directory in ('headers','align10'):
        for path in (work/directory).rglob('*'):
            if path.is_file() and path.suffix in {'.c','.cpp','.hpp','.ii','.i','.json'}:
                pack.include(work,path)
    listing=[(run,group) for runs in latest for run,group in zip(runs,groups,strict=True)]
    listing.extend((name,'headers') for name in ('header9-auto','header10-auto','header10-off'))
    for run,group in listing:
        base=work/run
        for file in ['run.json','results.json']+(['worker.json'] if group in numeric_groups else []):
            pack.include(work,base/file)
        pack.include(work,work/(run+'.log'))
        for case in obj(base/'run.json')['selection']:
            root=base/case
            for file in root.iterdir():
                if file.is_file() and file.suffix in {'.json','.jsonl'}:pack.include(work,file)
            for label in (['report'] if group in numeric_groups else ['a','b']):
                report=root/label
                for name in ('analysis-manifest.json','callgraph.json','report.sarif'):
                    pack.include(work,report/name)
                for unit in obj(report/'analysis-manifest.json')['units']:
                    pack.include(work,report/'units'/unit['unitId']/'uast.json')
    for tag in ('older10','reg10'):
        for file in (work/tag).rglob('*'):
            if not file.is_file() or file.suffix not in ('.c','.cpp','.json','.sarif','.h','.log'): continue
            parts=file.relative_to(work/tag).parts
            if 'units' in parts or 'domains' in parts or file.suffix=='.log' and file.name!='validation.log':continue
            if file.name not in ('phase-timings.json','scan_summary.json'):pack.include(work,file)
    for log in tests:
        raw=(work.parent/'dec20'/(log+'.log')).read_bytes()
        pack.add('tests10/'+log+'.log',raw.replace(str(here.parents[3]).encode(),b'$ROOT'))
    for p in ['attempt-one/post.log','attempt-one/check10-off-units.log','compact2.log','comp-post.log',
              'post.log','control10.log','headers.log','reg10.log']:
        pack.add(p,(work/p).read_bytes().replace(str(here.parents[3]).encode(),b'$ROOT'))
    for row in (work/'attempt-one/check10-off-units').glob('*/result.json'):pack.include(work,row)
    pack.save(folder/'final.tar.xz')

def packages(work):
    package(work)
    control.bundle(work,work/'control10',folder/'controls-final.tar.xz',10)
    visits.pack(work,folder/'visits-final.tar.xz',10)
    visits.pack(work/'grid',folder/'permutations-final.tar.xz',10)

def together(prior,current):
    assert not current.bank.keys() & prior.bank.keys()
    return ArchivePath('.',data=ChainMap(current.bank,prior.bank))

def test_counts(root):
    out={}
    for name,passed,failed in [('be-parser10-outer',432,0),('be-analyzer10',84,0),
                               ('be-spawn10',0,1),('be-spawn10-outer',1,0),
                               ('origin-before',0,1),('origin-after',1,0)]:
        body=(root/'tests10'/(name+'.log')).read_text()
        totals={k:int(n) for n,k in re.findall(r'^\s*(\d+) (passing|failing|pending)',body,re.M)}
        assert totals==dict(passing=passed,**(dict(failing=failed) if failed else {}))
        out[name]=totals
    title='locates each constructor field write at its initializer without borrowing an expression ID'
    for log in ('origin-before','origin-after','be-parser10-outer'):
        assert title in (root/'tests10'/(log+'.log')).read_text()
    assert not (root/'tests10/be-ref10.log').read_bytes()
    assert 'AST stream was incomplete' in (root/'tests10/be-spawn10.log').read_text()
    return out

def check(root):
    v10=obj(root/'v10/versions.json')
    prior=obj(root/'versions.json')
    for field in ('parent','engine','uast','extractor','sourceFileCount'):
        assert v10[field]==prior[field]
    assert digest(root/'v10/changes.patch')==v10['increment']
    for n in range(11):
        ver=v10['versions'][str(n)]
        assert digest(root/'v10'/overlay(n))==ver['patch']
        if n<10:assert prior['versions'][str(n)]==ver
    eng=obj(root/'check10-auto-dev/run.json')['engine']
    assert v10['versions']['10']['signature']==sig(eng)
    prev=obj(root/'check9-auto-dev/run.json')['engine']
    assert prev.keys()==eng.keys()
    assert sorted(k for k in prev if prev[k]!=eng[k])==['src/engine/parser/c-family/clang-uast.ts']
    stats={}
    for runs,previous in zip(latest,(auto,cli),strict=True):
        for run,before,group in zip(runs,previous,groups,strict=True):
            assert eng==obj(root/run/'run.json')['engine']
            plan=obj(root/group/'plan.json')
            rows=run_check(root,run,group,plan)
            assert rows==obj(root/before/'results.json')
            assert all(r['actual']==r['expected'] and not r['wrong'] for r in rows)
            stats[run]=summary(rows)
    retry='check10-off-units'
    assert 'Errno 122' in (root/'attempt-one/post.log').read_text()
    recovered=obj(root/retry/'results.json')
    for rec in recovered:
        assert obj(root/'attempt-one'/retry/rec['case']/'result.json')==rec
    checks={}
    for runs in (baseline,auto,cli,*latest):
        check=anchors.check_cases(root,dict(zip(groups[:5],runs[:5],strict=True)),runs not in latest)
        checks[runs[0]]=check
    assert checks[latest[0][0]]==checks[latest[1][0]]
    return dict(rounds=stats,anchors=checks,headers=headers.check(root,root),tests=test_counts(root),
                alignment=supplement.aligned(root,10),historical=supplement.singles(root,10),
                firstAttempt=dict(error=122,matchingRows=len(recovered)),
                controls=control.check(root,open_archive(folder/'controls-final.tar.xz'),10),
                visits=visits.check(open_archive(folder/'visits-final.tar.xz'),root,'initial',10),
                permutations=visits.check(open_archive(folder/'permutations-final.tar.xz'),root,'permutations4',10))

if __name__=='__main__':
    packages(Path(sys.argv[1]).resolve())
