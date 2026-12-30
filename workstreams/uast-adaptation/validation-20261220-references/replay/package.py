"""Make small read-only evidence bundles. No compiler binaries, corpora, build caches or private configuration."""
import argparse,json
from pathlib import Path
from catalog import cases,stages,suites,projects,project_folder,evidence,root,integration,base_engine
from bundle import Pack
from reference import load,digest

def report(pack,folder,path):
    for output in ['analysis-manifest.json','callgraph.json','report.sarif']:
        pack.include(folder,path/output)
    unit,=load(path/'analysis-manifest.json')['units']
    pack.include(folder,path/'units'/unit['unitId']/'uast.json')

def trials(work,out,final):
    pack=Pack()
    for group in suites:
        path=work/group
        for f in ('plan.json','reference.json','output.c'):pack.include(work,path/f)
        for name,item in load(path/'plan.json')['cases'].items():
            pack.include(work,path/name/('main.'+item['lang']))
    for stage,run,group in cases():
        if final!=run.startswith('final-'):continue
        path=work/run
        for f in ('run.json','results.json','worker.json'):pack.include(work,path/f)
        if final:pack.include(work,work/'final-control'/(run+'.json'))
        for name in load(path/'run.json')['selection']:
            case=path/name
            for f in ['profile.json','rules.json','compile_commands.json','measure.jsonl','result.json']:
                pack.include(work,case/f)
            report(pack,work,case/'report')
            if final:
                clean=work/'final-control'/run/name
                pack.include(work,clean/'request.json')
                report(pack,work,clean/'report')
    if final:
        for file in ('code.json','toolchain.json'):pack.include(work,work/'final-control'/file)
    else:
        for version in stages:
            if version!='base':pack.include(work,work/(version+'.patch'))
        pack.dump('base.json',dict(integration=integration,engine=base_engine))
    pack.save(out/('final.tar.xz' if final else 'development.tar.xz'))

def project_bundle(work,out):
    folder=work.parent
    pack=Pack()
    # The original project evidence has its own immutable checksums.
    pack.add('scope.json',folder/'dec20/scope21.json')
    for batch in ['refs1','refs1wide','refs2wide']:
        for file in ['inputs.sha','mapper.sha']:pack.include(folder,folder/batch/file)
    pack.include(folder,folder/'refs1wide/exr/manifest.json')
    for name in projects:
        batch=project_folder(name)
        old='beh10serial' if name=='exr' else 'beh10real'
        for f in ['audit/'+name+'.json',name+'/'+ 'manifest.json',name+'.out',name+'.targets.json',
                  name+'.hashes.json',name+'.packed.json',name+'.strict.code',name+'.time',name+'.db.sha']:
            pack.include(folder,folder/batch/f)
        for f in [name+'.out','audit/'+name+'.json',name+'.targets.json']:
            pack.include(folder,folder/old/f)
        for f in ('single','structure'):pack.include(folder,folder/'review'/f'{batch}-{f}-{name}.json')
    def scrub(p):
        return p.read_bytes().replace(str(root.parents[2]).encode(),b'$ROOT')
    for f in ['real5','audit5','wide5','wide5b','single5b','triage5']:
        pack.add('logs/'+f+'.log',scrub(work/(f+'.log')))
    pack.dump('attempts.json',[
        dict(tag='refs1',command='single',exit=1,reason='15 initial fingerprint differences',review='structure'),
        dict(tag='refs1wide',command='batch',exit=143,reason='interrupted before completion'),
        dict(tag='refs2wide',command='batch',exit=0,reason='completed, strict check separately recorded')])
    pack.save(out/'projects.tar.xz')

def test_bundle(work,out):
    pack=Pack()
    project=root.parents[2]
    for p in sorted((work/'regression').glob('batch-*.json')):
        pack.include(work,p)
    for f in ['proof-before','unit8-before','unit8-after','parser5','parser5b','parser8','analyzer8',
              'types8','targets4','matrix8','legacy8','regression8','snap']:
        data=(work/(f+'.log')).read_bytes()
        pack.add('logs/'+f+'.log',data.replace(str(project).encode(),b'$ROOT'))
    for f in ['parser8.code','analyzer8.code']:pack.add('logs/'+f,work/f)
    pack.dump('dependencies.json',{str(f.relative_to(root.parent)):digest(f)
               for f in sorted((root.parent/'validation-20261220-behavior/replay').iterdir())
               if f.is_file() and f.suffix in ('.py','.cjs')})
    pack.dump('executables.json',{n:digest(f) for n,f in {
        'extractor':project/'engine/native/clang-extractor/build/yasa-clang-extractor',
        'driver':project/'engine/native/clang-extractor/build/yasa-clang-driver',
        'plugin':work.parent/'plugin-v26/yasa-project-ast.so'}.items()})
    pack.save(out/'regression.tar.xz')

def dump_bundle(work,out):
    pack=Pack()
    folder=work/'export8'
    pack.include(folder,folder/'code.json')
    for mode in ['auto','off']:
        for group in suites:
            for name in load(work/group/'plan.json')['cases']:
                case=folder/mode/group/name
                manifest=case/'bulk/manifest.json'
                u,=load(manifest)['results']
                for path in (manifest,case/'checked.json',case/'single.json',case/'bulk'/u['output']):
                    pack.include(folder,path)
    pack.save(out/'dumps.tar.xz')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work',type=Path)
    parser.add_argument('targets',nargs='+',choices=['development','final','projects','regression','dumps'])
    parser.add_argument('--out',type=Path,default=evidence)
    args=parser.parse_args()
    for target in args.targets:
        folder=args.work.resolve()
        if target=='dumps':dump_bundle(folder,args.out)
        elif target=='projects':project_bundle(folder,args.out)
        elif target=='regression':test_bundle(folder,args.out)
        else:trials(folder,args.out,target=='final')
        print(target,'packed',flush=True)
