"""Pack only the evidence a reviewer needs. Leave compiler scratch and external headers out."""
import argparse
from pathlib import Path
from readback import catalog, digest, here, obj, signature
from receipts import frozen, header_checks, paired_results, release, sig
from archive import include_report
from bundle import Pack, open_archive
from pack_checks import logs


def include_runs(pack,root,folder,plan):
    pack.include(root,folder/'worker.json')
    for mode in catalog.modes:
        for name in plan['cases']:
            case=folder/mode/name
            for f in ('compile_commands.json','profile.json','rules.json','observed/measure.jsonl','observed/result.json'):
                pack.include(root,case/f)
            for key in ('observed','control'):
                pack.include(root,case/key/'request.json')
                include_report(pack,root,case/key/'report')


def programs(work,out):
    pack=Pack()
    for group,(_,before,after) in frozen.items():
        folder=work/group
        plan=obj(folder/'plan.json')
        for name in ('plan.json','reference.json','helper.c'):pack.include(work,folder/name)
        for name,case in plan['cases'].items():
            pack.include(work,folder/name/('main.'+case['lang']))
        for tag in (before,after):
            for f in ('run.json','auto.json','off.json'):pack.include(work,work/tag/f)
            include_runs(pack,work,work/tag,plan)
    dest=out/'cases.tar.xz'
    pack.save(dest)
    assert paired_results(open_archive(dest))==paired_results(work)


def headers(work,out):
    pack=Pack()
    root=work/'headers'
    for group in ('primary','controls'):
        folder=root/group
        pack.include(root,folder/'plan.json')
        include_runs(pack,root,folder,obj(folder/'plan.json'))
    dest=out/'headers.tar.xz'
    pack.save(dest)
    assert header_checks(open_archive(dest))==100


def trees(work,out):
    pack=Pack()
    for name in ('cases-out','abis'):
        for path in (work/name).rglob('*'):
            if path.is_file() and path.suffix in ('.json','.c','.cpp'):
                pack.include(work,path)
    pack.save(out/'trees.tar.xz')


def projects(work,out):
    root=work.parent
    pack=Pack()
    pack.add('identity.json',work/'aliases.json')
    for name in ('mapper.sha','inputs.sha','exr/manifest.json','exr.log'):
        pack.include(root,root/'refs10quota'/name)
    logs(pack,work,'wide10-quota.log')
    pack.add('table-wrappers.json',work/'too-many-casts.json')
    pack.add('scope.json',root/'dec20/scope21.json')
    for batch in ('refs10','refs10wide'):
        for f in ('inputs.sha','mapper.sha'):pack.include(root,root/batch/f)
    for p in catalog.projects:
        batch='refs10wide' if p=='exr' else 'refs10'
        for f in [p+'/manifest.json',p+'.out',p+'.hashes.json',
                  p+'.packed.json',p+'.strict.code',p+'.time',p+'.db.sha']:
            pack.include(root,root/batch/f)
        # The original strict check stopped at the first nonliteral in
        # the lookup table. Do not manufacture a completed single-file run.
        if p=='exr':continue
        for f in ['audit/'+p+'.json',p+'.targets.json']:pack.include(root,root/batch/f)
        for kind in ('single','structure'):
            pack.include(root,root/'review'/f'{batch}-{kind}-{p}.json')
    logs(pack,work,'r10real.log','r10real-single.code','r10audit.log','r10triage.log','wide10.log','single10.log')
    pack.save(out/'projects.tar.xz')


def tests(work,out):
    pack=Pack()
    for i in range(0,303,15):
        name='batch-%03d.json'%i
        pack.add('regression/'+name,work/'regression10'/name)
    for test in ('types10','parser10-direct','analyzer10','regression10','pNative'):
        assert (work/(test+'.code')).read_text().strip()=='0'
        logs(pack,work,test+'.log',test+'.code')
    logs(pack,work,'regression10-quota.code','regression10-quota.log',
         'pQuick.code','pQuick.log','parser10.log','parser10.code','matrix10.log','export10.log',
         'headers.log','cases-out.log','abis.log','before.log','preLimits.log','after.log','postLimits.log')
    dep=catalog.root.parent
    pack.dump('dependencies.json',{str(p.relative_to(dep)):digest(p) for folder in
          (dep/'validation-20261220-behavior/replay',catalog.here,catalog.root/'opensubdiv')
          for p in sorted(folder.iterdir()) if p.is_file() and p.suffix in ('.py','.cjs')})
    build=dep.parents[1]/'engine/native/clang-extractor/build'
    pack.dump('executables.json',{n:digest(p) for n,p in {'extractor':build/'yasa-clang-extractor',
        'driver':build/'yasa-clang-driver','plugin':work.parent/'plugin-v26/yasa-project-ast.so'}.items()})
    pack.save(out/'regression.tar.xz')


if __name__=='__main__':
    targets=dict(programs=programs,headers=headers,trees=trees,projects=projects,tests=tests)
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('targets',nargs='+',choices=list(targets))
    p.add_argument('--out',type=Path,default=here.parent/'evidence/r10')
    p.add_argument('--engine',type=Path,default=Path('engine'))
    a=p.parse_args()
    assert sig(signature(a.engine.resolve()))==release
    for name in a.targets:targets[name](a.work.resolve(),a.out.resolve())
