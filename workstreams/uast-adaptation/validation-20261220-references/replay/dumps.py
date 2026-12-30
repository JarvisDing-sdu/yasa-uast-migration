"""Exercise both official AST commands. Match all fields except timing and Clang process identities."""
import argparse,json,os,re,subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from catalog import suites,modes,final
from reference import save,digest,load,room,job_count,sha
from compare import signature,identifiers
from recheck import tree_check,obj

ids=re.compile(rb'"(id|clangDeclarationId|declarationId|declaration|selected|declared|specializationDeclId|clangAutomaticDestructor|inheritedFrom)":"(0x[\da-f]+)"')
timing=re.compile(rb'"(nativeAttemptMs|fallbackMs|totalMs)":\d+')

def canonical(path):
    mapping={}
    def replace(m):
        if m[2]==b'0x0': return m[0]
        token=mapping.setdefault(m[2],len(mapping)+1)
        return b'"'+m[1]+b'":"@'+str(token).encode()+b'"'
    data=timing.sub(rb'"\1":0',ids.sub(replace,path.read_bytes()))
    return {'hash':sha(data),'declarations':len(mapping)}

def witness(tree):
    """Order, operators and reference metadata must survive cross-unit name binding."""
    facts=[]
    stack=[tree]
    while stack:
        node=stack.pop()
        if isinstance(node,list):
            stack.extend(reversed(node))
            continue
        if not isinstance(node,dict):continue
        m=node.get('_meta',{})
        flags={k:m[k] for k in ['clangReferenceResult','clangLvalueCall','clangElementReference','clangStorageReference',
                               'clangArrayResult','clangIndexedReference','clangStoragePath'] if k in m}
        if flags or node.get('type') in ('AssignmentExpression','ConditionalExpression','ReferenceExpression','DereferenceExpression'):
            loc=m.get('originalLocation',{})
            facts.append([node.get('type'),node.get('operator'),loc.get('start',{}).get('line'),flags])
        stack.extend(reversed([v for k,v in node.items() if k not in ['_meta','loc'] and isinstance(v,(dict,list))]))
    return facts

def check(single,bulk,manifest,worker,source,entry,mode):
    m=obj(manifest)
    assert m['total']==m['completed']==1 and m['language']=='c-cpp' and m['astBackend']=='clang'
    row,=m['results']
    assert row['entryId']==entry and row['sourceFile']==source and row['exitCode']==0
    assert row['status']=='no_syntax_errors' and not row['conversionDiagnostics'] and not row['diagnostics']
    assert row['output']==entry+'.json'
    version='native' if mode=='auto' else 'cli'
    for file in [single,bulk]:
        ast=obj(file)
        tree_check(ast,source)
        metadata=ast['_meta']['compilerDump']
        assert metadata['entryId']==entry and metadata['sourceFile']==source
        assert metadata['frontend']['requested']==mode and metadata['frontend']['actual']==version
    a,b=canonical(single),canonical(bulk)
    assert a==b,(source,mode,a,b)
    facts=witness(ast)
    assert facts==witness(obj(worker)),(source,mode,'metadata changed during binding')
    return dict(**a,frontend=version,locations=len(facts))

def collect_one(engine,root,out,tag,group,case,record,mode):
    room(out)
    base=root/(tag+'-'+mode+'-'+group)/case
    db=base/'compile_commands.json'
    entry,=load(db)
    uid=identifiers(entry)
    file=root/group/case/('main.'+record['lang'])
    assert entry['file']==str(file) and digest(file)==record['sha']
    target=out/mode/group/case
    target.mkdir(parents=True)
    commands=[]
    for arg,source,report in [('--dumpAST',file,target/'single.json'),('--dumpAllAST',file.parent,target/'bulk')]:
        cmd=['node','--import','tsx','src/main.ts','--language','c-cpp','--astBackend','clang',
             '--compileCommands',str(db),'--sourcePath',str(source),*(['--nativeExtractor','off'] if mode=='off' else []),
             arg,'--report',str(report)]
        proc=subprocess.run(cmd,cwd=engine,timeout=95,capture_output=True,text=True)
        assert proc.returncode==0,(case,mode,arg,proc.stdout[-300:],proc.stderr[-300:])
        commands.append(cmd)
    worker,=(base/'report/units').glob('*/uast.json')
    result=check(target/'single.json',target/'bulk'/(uid+'.json'),target/'bulk/manifest.json',
                 worker,str(file),uid,mode)
    save(target/'checked.json',dict(commands=commands,result=result))
    return result

def collect(engine,root,out,tag,groups):
    out.mkdir(exist_ok=False)
    before=signature(engine)
    assert before==obj(root/(tag+'-control/code.json'))
    save(out/'code.json',before)
    for group in groups:
        for mode in modes:
            records=load(root/group/'plan.json')['cases']
            with ThreadPoolExecutor(max_workers=job_count()) as pool:
                results=list(pool.map(lambda kv:collect_one(engine,root,out,tag,group,*kv,mode),records.items()))
            assert signature(engine)==before
            print(group,mode,len(results),'matching trees,',sum(r['locations'] for r in results),'matched facts',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--engine',type=Path,default=Path('engine'))
    p.add_argument('--tag',default='final')
    p.add_argument('--groups',nargs='+',choices=list(suites),default=list(suites))
    a=p.parse_args()
    collect(a.engine.resolve(),a.work.resolve(),a.out.resolve(),a.tag,a.groups)
