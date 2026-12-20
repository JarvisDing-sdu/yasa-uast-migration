"""Compare official single and batch UAST exports, including varying ABIs in one process."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
from readback import catalog, digest, identifiers, obj, room, save, signature, tree_check, glib_cases
from receipts import frozen,followup,recheck,round13
from dumps import canonical

source="""long fetch(char *bytes,int n) {
    char displacement=n;
    long *address=(long*)(bytes+displacement);
    return *address + (long)sizeof(long);
}
"""
targets=[('i386-unknown-linux-gnu','-fsigned-char',4),
         ('x86_64-unknown-linux-gnu','-fsigned-char',8),
         ('x86_64-pc-windows-msvc','-fsigned-char',4),
         ('x86_64-unknown-linux-gnu','-funsigned-char',8),
         ('i386-unknown-linux-gnu','-funsigned-char',4)]
fields=['clangIntegerCast','clangElementBytes','clangSizeBytes','clangReturnedPointee','clangReferenceResult']
fields+=['clangIntegerFieldUpdate','clangDirectReceiver','clangByteAlias']


def evidence(tree):
    for node in tree if isinstance(tree,list) else [tree]:
        if not isinstance(node,dict):continue
        m=node.get('_meta',{})
        if m.get('clang',{}).get('integerType'):
            loc=m['originalLocation']
            yield ['integerType',m['clang']['integerType'],node['type'],Path(loc['sourcefile']).name,loc['start']['line']]
        for field in fields:
            if field in m:
                loc=m.get('originalLocation',{})
                yield [field,m[field],node['type'],Path(loc['sourcefile']).name,loc['start']['line']]
        for k,v in node.items():
            if k not in ('_meta','loc'):yield from evidence(v)


def invoke(engine,cmd):
    result=subprocess.run(cmd,cwd=engine,timeout=180,capture_output=True,text=True)
    assert result.returncode==0,(cmd,result.stdout[-200:],result.stderr[-340:])
    return cmd


def argv(db,mode,source,target,uid=None):
    cmd=['node','--import','tsx','src/main.ts','--language','c-cpp','--astBackend','clang',
         '--compileCommands',str(db),'--sourcePath',str(source)]
    if mode=='off':cmd+=['--nativeExtractor','off']
    cmd+=['--dumpAST','--cCompileEntry',uid] if uid else ['--dumpAllAST','--workerCount','1']
    return [*cmd,'--report',str(target)]


def target_entries(directory):
    for triple,signed,size in targets:
        for lang,tool,standard in [('c','clang','c11'),('cpp','clang++','c++17')]:
            f=str(directory/('main.'+lang))
            yield dict(directory=str(directory),file=f,arguments=[
                tool,'--target='+triple,signed,'-std='+standard,'-c',f]),size,signed=='-funsigned-char'


def agree(directory,db,mode,item,uid,gaps):
    bulk=directory/'bulk'
    manifest=obj(bulk/'manifest.json')
    assert manifest['language']=='c-cpp' and manifest['astBackend']=='clang'
    assert manifest['total']==manifest['completed']==len(obj(db))
    row,=[x for x in manifest['results'] if x['entryId']==uid]
    assert row['sourceFile']==item['file'] and row['exitCode']==0 and row['output']==uid+'.json'
    assert not row['diagnostics'] and row['conversionDiagnostics']==gaps
    assert row['status']==('partial_conversion' if gaps else 'no_syntax_errors')
    single=directory/(uid+'.json')
    assert canonical(single)==canonical(bulk/(uid+'.json')),(mode,uid,'tree')
    ast=obj(single)
    tree_check(ast,item['file'],gaps)
    meta=ast['_meta']['compilerDump']
    assert meta['entryId']==uid and meta['sourceFile']==item['file'] and meta['argv']==item['arguments']
    assert meta['frontend']['requested']==mode
    return list(evidence(ast)),meta['frontend']['actual']


def check_model(facts,item,size,unsigned,*,with_alias):
    expected=[
        ['clangIntegerCast',dict(bits=8,unsigned=unsigned),'CastExpression',Path(item['file']).name,2],
        ['clangElementBytes',size,'CastExpression',Path(item['file']).name,3],
        ['clangSizeBytes',size,'CallExpression',Path(item['file']).name,4],
    ]
    if with_alias:
        resolved={'--target=i386-unknown-linux-gnu':'unsigned int',
                  '--target=x86_64-unknown-linux-gnu':'unsigned long',
                  '--target=x86_64-pc-windows-msvc':'unsigned long long'}[item['arguments'][1]]
        expected[2:2]=[['integerType',resolved,'CallExpression',Path(item['file']).name,4]]
        expected.append(['integerType',resolved,'Identifier',Path(item['file']).name,4])
    assert facts==expected,(item['arguments'][:3],facts,expected)


def models(engine,root,with_alias):
    directory=root/'source'
    directory.mkdir(parents=True)
    for lang in ('c','cpp'):(directory/('main.'+lang)).write_text(source)
    entries=list(target_entries(directory))
    db=root/'compile_commands.json'
    save(db,[item for item,_,_ in entries])
    for mode in catalog.modes:
        dest=root/mode
        dest.mkdir()
        commands=[invoke(engine,argv(db,mode,directory,dest/'bulk'))]
        for item,size,unsigned in entries:
            uid=identifiers(item)
            commands.append(invoke(engine,argv(db,mode,Path(item['file']),dest/(uid+'.json'),uid)))
            markers,actual=agree(dest,db,mode,item,uid,{})
            check_model(markers,item,size,unsigned,with_alias=with_alias)
            print(mode,actual,item['file'].split('/')[-1],item['arguments'][1],unsigned,size,flush=True)
        save(dest/'commands.json',commands)


def paired(work,root,engine,mode,stage,name):
    directory=root/mode/name
    directory.mkdir(parents=True,exist_ok=False)
    room(directory)
    case=work/stage/mode/name
    db=case/'compile_commands.json'
    item,=obj(db)
    uid=identifiers(item)
    src=Path(item['file'])
    unit,=(case/'observed/report/units').glob('*/uast.json')
    previous=obj(unit)
    gaps=previous['_meta']['clangBackend']['unsupported']
    commands=[invoke(engine,argv(db,mode,src.parent,directory/'bulk')),
              invoke(engine,argv(db,mode,src,directory/(uid+'.json'),uid))]
    save(directory/'commands.json',commands)
    markers,actual=agree(directory,db,mode,item,uid,gaps)
    assert actual==('native' if mode=='auto' else 'cli')
    assert markers==list(evidence(previous)),(name,markers,list(evidence(previous)))
    return len(markers)


def run(work,out,engine,jobs,scope):
    before=signature(engine)
    out.mkdir()
    save(out/'code.json',before)
    if scope=='models':
        from receipts import latest, readonly, sig
        models(engine,out/'targets',sig(before) in (latest,readonly))
    else:
        registry=followup if scope=='final' else frozen
        if scope=='transfer':registry={'glib':(glib_cases,'glib10','glib11')}
        if scope=='raster':registry={'raster':(None,'raster11','raster12')}
        if scope=='r13':registry={g:round13[g] for g in ('raster','qualifiers')}
        if scope=='r12':
            registry={g:recheck[g] for g in ('aliases','glib','fields','bounds','limits','suite','vision')}
        for group in sorted(registry,key=lambda g:g=='vision'):
            _,_,stage=registry[group]
            assert obj(work/stage/'worker.json')['engine']==before
            cases=obj(work/group/'plan.json')['cases']
            for mode in catalog.modes:
                with ThreadPoolExecutor(jobs) as pool:
                    counts=list(pool.map(lambda n:paired(work,out,engine,mode,stage,n),cases))
                print(group,mode,len(counts),'trees,',sum(counts),'annotations',flush=True)
    assert before==signature(engine)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('scope',choices=('models','programs','final','transfer','r12','raster','r13'))
    cli.add_argument('inputs',type=Path)
    cli.add_argument('output',type=Path)
    cli.add_argument('--engine',type=Path,default=Path('engine'))
    cli.add_argument('--jobs',type=int,choices=(1,2,3),default=2)
    a=cli.parse_args()
    run(a.inputs.resolve(),a.output.resolve(),a.engine.resolve(),a.jobs,a.scope)
