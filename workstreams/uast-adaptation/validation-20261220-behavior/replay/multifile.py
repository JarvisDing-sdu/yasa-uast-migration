"""Freeze source trees, compile/link/run each build, and compare the exact locations."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import json,os,sys,subprocess
from units import builds
from reference import standard,room,job_count,support,save,load,digest,sha
from compare import score,config,identifiers,signature,trace,export_mode,frontend_flags,actual_frontend

def flags(extension,offset):
    return [standard(extension),'-DOFFSET='+str(offset)]

def check_native(folder,name,item):
    root=folder/name.split('_')[0]/'src'
    room(folder)
    actual=[]
    for cc,cxx,opt in [(os.environ.get('CC','clang'),os.environ.get('CXX','clang++'),x)
                       for x in ('-O0','-O2')]+[('gcc','g++','-O2')]:
        with TemporaryDirectory(dir=folder) as tmp:
            objects=[]
            for unit in [root/file for file in item['files'] if file!='api.h']+[folder/'support.c']:
                lang=unit.suffix[1:]
                obj=unit.name+'.o'
                cmd=[cc if lang=='c' else cxx,*flags(lang,item['offset']),opt,'-Wall','-Wextra',
                     '-Werror','-pedantic-errors','-c',unit,'-o',obj]
                subprocess.run(cmd,check=True,cwd=tmp,timeout=30)
                objects.append(obj)
            driver=cxx if any(n.endswith('.cpp') for n in item['files']) else cc
            subprocess.run([driver,*objects,'-o','program'],check=True,cwd=tmp,timeout=30)
            output=subprocess.check_output(['./program'],text=True,cwd=tmp,timeout=5)
            want=''.join(f'{line} {v}\n' for line,v in zip(item['sites'],item['expected'],strict=True))
            assert output==want,(name,want,output)
            actual.append(dict(cc=Path(cc).name,cxx=Path(cxx).name,opt=opt,output=output))
    return name,actual

def freeze(dest):
    room(dest.parent)
    dest.mkdir()
    items={}
    for name,files,expected in builds():
        assert len(expected)==2 and '_' not in name
        src=dest/name/'src'
        src.mkdir(parents=True)
        for filename,body in files.items():
            (src/filename).write_text(body)
        main,=[f for f in files if f.startswith('main.')]
        sites=[n for n,s in enumerate(files[main].splitlines(),1) if 'observe_value(' in s]
        for offset,want in enumerate(expected):
            assert len(sites)==len(want) and set(want)==set('AB_')
            items[name+'_'+str(offset)]=dict(offset=offset,files={f:digest(src/f) for f in files},
                                            main=main,sites=sites,expected=want)
    (dest/'support.c').write_text(support)
    save(dest/'plan.json',dict(group='units',cases=items,support=digest(dest/'support.c'),
                               fixtures=digest(Path(__file__).with_name('units.py'))))
    print(digest(dest/'plan.json'),len(items),'builds',sum(len(r['sites']) for r in items.values()),flush=True)
    with ThreadPoolExecutor(max_workers=job_count()) as pool:
        results=dict(pool.map(lambda kv:check_native(dest,*kv),items.items()))
    save(dest/'reference.json',dict(plan=digest(dest/'plan.json'),trials=results))
    print('reference',digest(dest/'reference.json'),flush=True)

if __name__=='__main__' and sys.argv[1]=='freeze':
    freeze(Path(sys.argv[2]).resolve())

def run(engine,suite,folder,name,item):
    room(folder)
    out=folder/name
    out.mkdir()
    src=suite/name.split('_')[0]/'src'
    sources={str(src/f):(src/f).read_text().splitlines() for f in item['files']}
    main=str(src/item['main'])
    db,profile=out/'compile_commands.json',out/'profile.json'
    entries={}
    for f,checksum in item['files'].items():
        source=src/f
        assert digest(source)==checksum
        if f=='api.h':continue
        lang=source.suffix[1:]
        argv=['clang' if lang=='c' else 'clang++',*flags(lang,item['offset']),'-c',str(source)]
        entry=dict(file=str(source),directory=str(src),arguments=argv)
        entries[identifiers(entry)]=entry
    assert len(entries)==3
    save(db,list(entries.values()))
    save(profile,dict(version=1,profileId=name,units=[dict(entryId=k,domainId=name) for k in entries]))
    def invoke(tag,argv):
        cmd=['node','--import','tsx','src/main.ts','--language','c-cpp','--compileCommands',db,
             '--astBackend','clang',*frontend_flags(),*argv]
        with (out/(tag+'.log')).open('x') as log:
            subprocess.run(cmd,cwd=engine,stdout=log,stderr=log,check=True,timeout=120)
    units={}
    for eid,entry in entries.items():
        path=Path(entry['file'])
        tree=out/(path.name+'.tree.json')
        invoke(path.name,['--sourcePath',path,'--dumpAST','--report',tree])
        doc=load(tree)
        md=doc['_meta']
        dump=md['compilerDump']
        assert doc['type']=='CompileUnit' and doc['language']==path.suffix[1:] and md['parseErrors']==[]
        assert dump['entryId']==eid and dump['sourceFile']==str(path) and dump['argv']==entry['arguments']
        assert dump['frontend']['requested']==export_mode() and dump['directory']==str(src)
        assert dump['frontend']['actual']==actual_frontend()
        assert not md['clangBackend']['unsupported']
        unit_id=sha(json.dumps([name,name,eid],separators=(',',':')).encode())
        units[unit_id]=str(path)
    results=[]
    for label in ('a','b'):
        rules=out/(label+'.json')
        save(rules,config(label))
        report=out/label
        invoke(label,['--sourcePath',src,'--buildProfile',profile,'--ruleConfigFile',rules,
                      '--dumpAllCG','--report',report])
        data=load(report/'analysis-manifest.json')
        assert data['status']=='complete' and data['astBackend']=='clang' and data['language']=='c-cpp'
        assert data['inputs']==dict(compileCommands=digest(db),buildProfile=digest(profile),ruleConfig=digest(rules))
        assert not data['uncoveredSources'] and not data['unselected'] and not data['diagnostics']
        domain,=data['domains']
        assert domain['domainId']==name and domain['entryPointCount']==1 and len(domain['units'])==3
        assert len(data['units'])==3 and set(domain['units'])==set(units)
        assert {u['unitId']:u['sourceFile'] for u in data['units']}==units
        assert data['nativeExtractor']==export_mode()
        assert all(u['status']=='analyzed' and not u['diagnostics'] and u['frontend']['actual']==actual_frontend()
                   for u in data['units'])
        results.append(trace(load(report/'report.sarif'),main,item['sites'],label,sources))
    assert all(digest(src/f)==s for f,s in item['files'].items())
    row=dict(case=name,frontend=actual_frontend(),gaps={},**score(item,results))
    print(name,row['expected'],row['actual'],len(row['wrong']),row['repeats'],flush=True)
    save(out/'result.json',row)
    return row

def analyze(suite,engine,dest,selection):
    ticket=load(suite/'reference.json')
    assert digest(suite/'plan.json')==ticket['plan']
    items=load(suite/'plan.json')['cases']
    selection=selection or list(items)
    assert len(selection)==len(set(selection)) and set(selection)<=set(items)
    for name in selection:
        record=items[name]
        want=''.join(f'{line} {v}\n' for line,v in zip(record['sites'],record['expected'],strict=True))
        assert [x['output'] for x in ticket['trials'][name]]==[want]*3
    dest.mkdir()
    before=signature(engine)
    save(dest/'run.json',dict(suite=ticket['plan'],engine=before,selection=selection,requested=export_mode()))
    with ThreadPoolExecutor(max_workers=job_count()) as pool:
        rows=list(pool.map(lambda name:run(engine,suite,dest,name,items[name]),selection))
    assert before==signature(engine)
    save(dest/'results.json',rows)
    print(len(rows),'builds',sum(len(x['wrong']) for x in rows),'wrong')
    if any(x['wrong'] or x['repeats'] for x in rows):
        raise SystemExit(3)

if __name__=='__main__' and sys.argv[1]=='analyze':
    analyze(*(Path(x).resolve() for x in sys.argv[2:5]),sys.argv[5:])
