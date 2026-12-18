from pathlib import Path
import json,sys
if not __debug__: raise SystemExit('Requires assertions enabled')
base=Path(__file__).resolve().parent
out=Path(sys.argv[1]) if len(sys.argv)>1 else base/'out'
manifest=json.loads((out/'batch'/'manifest.json').read_text())
db={d['file']:d['arguments'] for d in json.loads((out/'compile_commands.json').read_text())}
expected={str(base/'src'/(s+'.cpp')) for s in ['plain','post','pointer','visible']}
assert sorted(x['sourceFile'] for x in manifest['results'])==sorted(expected)==sorted(db)
def nodes(t):
    if isinstance(t,list):
        for item in t: yield from nodes(item)
    if isinstance(t,dict):
        if 'type' in t: yield t
        for k,v in t.items():
            if k not in ('_meta','loc'):yield from nodes(v)
for x in manifest['results']:
    source=x['sourceFile']
    tag=Path(source).stem
    visible=tag=='visible'
    expected_diag={'dependent_name_resolution':1,'dependent_assignment_target':1} if visible else {}
    assert x['diagnostics']==0 and x['conversionDiagnostics']==expected_diag and x['exitCode']==0
    assert x['status']==('partial_conversion' if visible else 'no_syntax_errors')
    for f in [out/(tag+'.json'),out/'batch'/x['output']]:
        t=json.loads(f.read_text())
        assert t['type']=='CompileUnit' and t['languageVersion']=='c++17'
        meta=t['_meta']
        c=meta['compilerDump']
        assert c['entryId']==x['entryId'] and c['argv']==db[source] and c['sourceFile']==source
        assert c['backend']=='clang' and c['status']==x['status']
        # Carry compiler warnings separately from the parser and structure checks.
        for line in c["compilerStderr"].splitlines():
            if line.strip():
                print("COMPILER", tag, line)
                assert line.startswith("warning: "), line
        assert meta['clangBackend']['unsupported']==expected_diag and not meta['parseErrors']
        fun,=[n for n in t['body'] if n['type']=='FunctionDefinition' and n['id']['name']=='write']
        assert fun['_meta']['clangTemplate']['kind']=='FunctionTemplateDecl'
        body=list(nodes(fun['body']))
        stmt,=[n for n in body if n['type']=='AssignmentExpression']
        lhs,rhs=stmt['left'],stmt['right']
        assert stmt['operator']=='=' and stmt['_meta']['clang']['type']==('int' if tag=='pointer' else '<dependent type>')
        assert rhs['type']=='CallExpression' and rhs['arguments']==[] and rhs['callee']['name']=='input'
        prototype,=[n for n in t['body'] if n['_meta'].get('prototype')=='input']
        assert rhs['callee']['_meta']['clangDeclarationId']==prototype['_meta']['clang']['id']
        assert [n['callee']['name'] for n in body if n['type']=='CallExpression']==(['operator*','input'] if visible else ['input'])
        assert bool(stmt['_meta'].get('clangDependentAssignment'))==visible
        if visible:
            assert lhs['type']=='CallExpression' and lhs['callee']['name']=='operator*'
            lookup=lhs['callee']['_meta']
            assert lookup['clangDependent'] and not lookup.get('clangDeclarationId')
            operand,=lhs['arguments']
        else:
            assert lhs['type']=='DereferenceExpression'
            operand=lhs['argument']
        incs=[n for n in body if n['type']=='UnaryExpression' and n['operator']=='++']
        assert len(incs)==int(tag!='plain')
        if incs:
            assert operand is incs[0] and operand['isSuffix'] is True
            operand=operand['argument']
        assert operand['type']=='Identifier' and operand['name']=='it'
        assert sum(n['type']=='Identifier' and n['name']=='it' for n in body)==1
        for n in nodes(stmt):
            m=n['_meta']; loc=m['originalLocation']
            assert loc['sourcefile']==source and loc['start']['line']==3 and not m['originalColumnKnown']
        print('PASS',tag,f.parent.name,c['frontend']['actual'],lhs['type'],'increments',len(incs),'input()',1,'line',3,x['status'])
