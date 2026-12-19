"""Return to original triggering units before comparing complete targets."""
import json, os, subprocess, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from check_projects import D, ROOT, pos, kind, ident, verify_input, entry_id

def run(label):
    outdir=D/'next'/('inspect-'+label)
    outdir.mkdir()
    report={}
    for p,file in [('zxing','AZDecoder.cpp'),('flatbuffers','reflection.cpp')]:
        db=D/(p+'-build/compile_commands.json')
        record,=[r for r in json.loads(db.read_bytes()) if Path(r['file']).name==file]
        entry=entry_id(record)
        path=outdir/(entry+'.json')
        subprocess.run(['node','--import','tsx','src/main.ts','--language','c-cpp','--dumpAST',
            '--sourcePath',record['file'],'--compileCommands',str(db),'--report',str(path)],
            cwd=ROOT/'engine',check=True)
        tree=json.loads(path.read_bytes())
        base,=[r for r in json.loads((D/'candidate'/p/'manifest.json').read_bytes())['results'] if r['entryId']==entry]
        after=tree['_meta']['clangBackend']['unsupported']
        verify_input(tree,{**base,'conversionDiagnostics':after},record,db)
        change=dict(base['conversionDiagnostics'])
        events=[]
        if p=='zxing':
            assert change.pop('OpaqueValueExpr')==1
            change['catch_copy_semantics']=1
            c,=[n for n in kind(tree,'CatchClause') if pos(n)[0]==record['file'] and pos(n)[1]==370]
            arg,=c['parameter']
            value,=arg['init']['arguments']
            assert value['_meta']['clangExceptionObject']['declarationId']==arg['id']['_meta']['clangDeclarationId']
            assert pos(value)==(record['file'],370)
            events.append(dict(line=370,signature=arg['_meta']['clangCatchCopy']['constructorType']))
        else:
            for n in kind(tree,'ClassDefinition'):
                m=n['_meta']
                if not pos(n)[0].endswith('/reflection_generated.h'): continue
                if m.get('clangBases',[{}])[0].get('type')!='::flatbuffers::Table':continue
                assert [ident(s) for s in n['supers']]==['flatbuffers::Table']
                assert m.get('clangInheritance')=='single_nonvirtual'
                events.append(dict(line=pos(n)[1],derived=ident(n['id']),base='flatbuffers::Table'))
            assert events
            change['cpp_baseclass_semantics']-=len(events)
            if not change['cpp_baseclass_semantics']:del change['cpp_baseclass_semantics']
        assert change==after,(change,after)
        report[file]=dict(entry=entry,events=events,before=base['conversionDiagnostics'],after=after)
        print(file,len(events),'locations')
    (D/'next'/(label+'-witness.json')).write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':
    run(sys.argv[1])
