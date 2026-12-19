"""Compare Clang declarations to the two official C++ UAST exports."""
from pathlib import Path
from hashlib import sha256
import sys, os, json, subprocess, shutil
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from check_projects import entry_id, fun, kind, verify_input, pos, ident

D=Path(os.environ['D'])
ROOT=Path(os.environ['ROOT'])
HERE=Path(__file__).resolve().parent
W=D/'next'
if not __debug__:
    raise RuntimeError('Run with assertions enabled')

def bases(t,src):
    result={}
    for n,p,f in [('Explicit','Parent','root'),('Near','local::Parent','nested'),('Alias','Parent','root'),
                  ('Far','lib::Base','x'),('Close','project::lib::Base','y')]:
        record,=[c for c in kind(t,'ClassDefinition') if ident(c['id'])==n]
        assert pos(record)[0]==str(src) and record['_meta']['clangInheritance']=='single_nonvirtual'
        assert [ident(b) for b in record['supers']]==[p]
        read,=[e for e in kind(record,'MemberAccess') if ident(e['property'])==f]
        assert read['object']['type']=='ThisExpression'
        result[n]={'super':p,'read':f,'line':pos(read)[1]}
    return result

def catch(t,src):
    results=[]
    for f in ['by_value','by_ref','explicit_copy','by_scalar','blank','other']:
        c,=kind(fun(t,src,f),'CatchClause')
        if f=='other':
            assert not c['parameter'] and c['_meta']['cppCatchAll']
        else:
            param,=c['parameter']
            assert param['_meta']['isCatchParam']
            if f in ('explicit_copy','blank'):
                assert param['init']['type']=='NewExpression'
                operand,=param['init']['arguments']
                meta=operand['_meta']
                assert meta['clangSynthetic'] and meta['clang']['kind']=='OpaqueValueExpr'
                assert meta['clangExceptionObject']['declarationId']==param['id']['_meta']['clangDeclarationId']
                assert param['_meta']['clangCatchCopy']['constructorType']=='void (const Copy &)'
                assert pos(operand)[0]==str(src) and pos(operand)[1]==pos(param)[1]
            else:
                assert not param.get('init') and not param['_meta'].get('clangCatchCopy')
        results.append(f)
    diag=t['_meta']['clangBackend']['unsupported']
    assert diag.get('catch_copy_semantics')==2 and 'OpaqueValueExpr' not in diag
    return results

def run(label):
    inputs=W/'probe-source'
    inputs.mkdir(parents=True,exist_ok=True)
    out=W/('probes-'+label)
    out.mkdir()
    db=inputs/'compile_commands.json'
    records=[]
    for source in ['qualified.cpp','catches.cpp']:
        p=inputs/source
        if p.exists():assert p.read_bytes()==(HERE/source).read_bytes()
        else:shutil.copyfile(HERE/source,p)
        records.append(dict(directory=str(inputs),file=str(p),arguments=[os.environ['CXX'],'-std=c++17','-c',str(p)]))
    cmd=json.dumps(records)
    if db.exists():assert db.read_text()==cmd
    else:db.write_text(cmd)
    def cli(flag,source,report):
        subprocess.run(['node','--import','tsx','src/main.ts','--language','c-cpp',flag,
                        '--sourcePath',str(source),'--compileCommands',str(db),
                        '--report',str(report),'--workerCount','2'],cwd=ROOT/'engine',check=True)
    cli('--dumpAllAST',inputs,out/'bulk')
    manifest=json.loads((out/'bulk/manifest.json').read_bytes())
    assert manifest['completed']==manifest['total']==2
    report={}
    for line in records:
        src=Path(line['file'])
        rec,=[r for r in manifest['results'] if r['entryId']==entry_id(line)]
        assert rec['diagnostics']==0 and rec['frontend']['actual']=='native'
        cli('--dumpAST',src,out/(src.stem+'.json'))
        checks=[]
        for path in [out/'bulk'/rec['output'],out/(src.stem+'.json')]:
            root=json.loads(path.read_bytes())
            verify_input(root,rec,line,db)
            checks.append((bases if src.stem=='qualified' else catch)(root,src))
        assert checks[0]==checks[1]
        report[src.name]=dict(sha256=sha256(src.read_bytes()).hexdigest(),
                               evidence=checks[0],diagnostics=rec['conversionDiagnostics'])
    (W/(label+'-probe.json')).write_text(json.dumps(report,indent=2)+'\n')
    print(label,'both CLIs verified',report)

if __name__=='__main__':
    run(sys.argv[1])
