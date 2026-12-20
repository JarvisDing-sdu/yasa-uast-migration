"""Store R11 observations and their unchanged R10 controls, never a new expected answer."""
import argparse
import json
from pathlib import Path
import zlib
from pack import Pack, include_runs, logs
from readback import catalog, here, sig, signature, obj, digest, sha, vision
from receipts import followup, validated, release
from identity import check as alias_evidence


def global_constructors(directory):
    """Trace worker diagnostics through compiler offsets without archiving preprocessed third-party code."""
    single,=(directory/'report/units').iterdir()
    def raw(name):
        file=single/name
        return file.read_bytes() if file.is_file() else zlib.decompress((single/(name+'.zlib')).read_bytes())
    declarations,text,maps=(raw(k) for k in ('declarations.json','unit.ii','source-map.json'))
    segments=json.loads(maps)
    rows=[]
    for info in json.loads(declarations)['unsupported']:
        if not info.get('globalInitializer'):continue
        n=text.count(b'\n',0,info['offset'])+1
        seg,=[r for r in segments if r['generatedStartLine']<=n<=r['generatedEndLine']]
        site=seg['origin']
        assert site['system'] and site['file']==site['physicalFile']
        rows.append(dict(**info,generated=n,line=site['line']+n-seg['generatedStartLine'],file=site['physicalFile']))
    return dict(declarations=sha(declarations),map=sha(maps),text=sha(text),rows=rows)


def programs(work,out):
    pack=Pack()
    for group,(_,prior,current) in followup.items():
        src=work/group
        plan=obj(src/'plan.json')
        for name in ('plan.json','reference.json','helper.c'):pack.include(work,src/name)
        for name,item in plan['cases'].items():pack.include(work,src/name/('main.'+item['lang']))
        # The two earlier runs already reside in r10/cases.tar.xz.
        for tag in ([current] if group in ('suite','limits') else [prior,current]):
            assert sig(obj(work/tag/'worker.json')['engine'])==(validated if tag==current else release)
            for name in ('run.json','auto.json','off.json'):pack.include(work,work/tag/name)
            include_runs(pack,work,work/tag,plan)
            logs(pack,work,tag+'.log')
    check={run:{mode:global_constructors(work/run/mode/'mat-element/observed')
                for mode in catalog.modes} for run in ('vision10','vis11')}
    pack.dump('system-origin.json',check)
    assert digest(vision.base/vision.library)==vision.header
    logs(pack,work,'vision-freeze.log','vis10.log','fp2.log','bp1.log',
         'bp2.log','fp3.log','vis11pre.log')
    pack.save(out/'cases.tar.xz')


def headers(work,out,edition='11'):
    pack=Pack()
    root=work/('headers'+edition)
    for group in ('primary','controls'):
        folder=root/group
        pack.include(root,folder/'plan.json')
        include_runs(pack,root,folder,obj(folder/'plan.json'))
    logs(pack,work,'headers'+edition+'.log')
    pack.save(out/'headers.tar.xz')


def trees(work,out):
    pack=Pack()
    for name in ('trees11','models11'):
        for path in (work/name).rglob('*'):
            if path.is_file() and path.suffix in {'.json','.c','.cpp'}:pack.include(work,path)
        logs(pack,work,name+'.log')
    pack.save(out/'trees.tar.xz')


def projects(work,out,edition='11'):
    root=work.parent
    pack=Pack()
    pack.add('scope.json',root/'dec20/scope21.json')
    prefix='refs'+edition
    pack.dump('identity.json',alias_evidence(root,prefix))
    for batch in (prefix,prefix+'wide'):
        for name in ('inputs.sha','mapper.sha'):pack.include(root,root/batch/name)
    for p in catalog.projects:
        batch='refs'+edition+('wide' if p=='exr' else '')
        for name in ['audit/'+p+'.json',p+'/manifest.json',p+'.out',p+'.targets.json',p+'.hashes.json',
                     p+'.packed.json',p+'.strict.code',p+'.time',p+'.db.sha']:
            pack.include(root,root/batch/name)
        for kind in ('single','structure'):
            pack.include(root,root/'review'/f'{batch}-{kind}-{p}.json')
    logs(pack,work,*[n.replace('11',edition) for n in (
        'r11real.log','r11real-single.code','r11audit.log','r11triage.log','wide11.log','single11.log')])
    if edition=='12':
        for f in ['exr/manifest.json','mapper.sha','inputs.sha','exr.db.sha']:
            pack.include(root,root/'incomplete12wide'/f)
        for p in catalog.projects:
            pack.add('impact/'+p+'.json',work/'impact'/(p+'.json'))
        pack.add('partify.json',work/'partify/check.json')
        logs(pack,work,'wide12-first.log','wide12-first.code','r12retry.log','r12audit-first.log',
             'impact.log','impact-exr.log')
    pack.save(out/'projects.tar.xz')


def tests(work,out,edition='11'):
    pack=Pack()
    for i in range(0,303,15):
        f='batch-%03d.json'%i
        pack.add('regression/'+f,work/('regression'+edition)/f)
    for target in ('types','parser','analyzer','regression'):
        test=target+edition
        assert (work/(test+'.code')).read_text().strip()=='0'
        logs(pack,work,test+'.log',test+'.code')
    logs(pack,work,'matrix'+edition+'.log','export'+edition+'.log')
    if edition=='13':
        logs(pack,work,'parser13-blocked.log','regression13-first.log','regression13-first.code')
        assert digest(work.parent/'plugin-v26/yasa-clang-driver')==digest(
            catalog.root.parents[2]/'engine/native/clang-extractor/build/yasa-clang-driver')
        for key in ('parser','analyzer'):
            listing=key+'13.files'
            logs(pack,work,listing)
            scripts=(work/listing).read_text().splitlines()
            engine=catalog.root.parents[2]/'engine'
            pack.dump(key+'-files.json',{s:digest(engine/s) for s in scripts})
            for suffix in ('code','log'):
                prior=key+'13-first.'+suffix
                if (work/prior).is_file():logs(pack,work,prior)
    if edition=='12':
        for group in ('a','b'):
            logs(pack,work,*['parser12-'+group+'.'+suffix for suffix in ('log','files','code')])
        logs(pack,work,'parser12-interrupted.log','parser12-interrupted.code','parser12-diagnose.log',
             'parser12-diagnose.code','parser12-visible.log','parser12-sandbox.log','parser12-sandbox.code',
             'focus12.log')
        scripts=sorted((catalog.root.parents[2]/'engine/test/c-family/parser').glob('test-*.ts'))
        pack.dump('parser-files.json',{'test/c-family/parser/'+f.name:digest(f) for f in scripts})
    build=catalog.root.parents[2]/'engine/native/clang-extractor/build'
    pack.dump('executables.json',{n:digest(p) for n,p in {'extractor':build/'yasa-clang-extractor',
        'driver':build/'yasa-clang-driver','plugin':work.parent/'plugin-v26/yasa-project-ast.so'}.items()})
    pack.save(out/'regression.tar.xz')


if __name__=='__main__':
    targets=dict(programs=programs,headers=headers,trees=trees,projects=projects,tests=tests)
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('targets',nargs='+',choices=list(targets))
    p.add_argument('--out',type=Path,default=here.parent/'evidence/r11')
    p.add_argument('--engine',type=Path,default=Path('engine'))
    a=p.parse_args()
    assert sig(signature(a.engine.resolve()))==validated
    for name in a.targets:targets[name](a.work.resolve(),a.out.resolve())
