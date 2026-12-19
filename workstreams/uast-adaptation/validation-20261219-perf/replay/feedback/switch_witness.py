"""One Clang source oracle for a real switch with nested cases and macros."""
import json, shlex, sys, subprocess, os, re
from pathlib import Path
from collections import Counter
from hashlib import sha256
from compression import zstd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from check_projects import D, ROOT, pos, kind, ident, name, entry_id, verify_input
from look import walk
HERE = D/'next'
source = D/'abseil/absl/debugging/internal/demangle_rust.cc'
db = D/'abseil-build/compile_commands.json'
record, = [r for r in json.loads(db.read_bytes()) if r['file'] == str(source)]
symbol='RustSymbolParser::Parse'
entry=entry_id(record)
if not __debug__:raise RuntimeError('Enable assertions')


def reference():
    args=record.get('arguments') or shlex.split(record['command'])
    if '-o' in args:
        i=args.index('-o')
        del args[i:i+2]
    args.remove('-c')
    args.extend(['-fsyntax-only','-Xclang','-ast-dump=json','-Xclang','-ast-dump-filter='+symbol])
    result=subprocess.run(args,cwd=record['directory'],capture_output=True,check=True)
    text=result.stdout.decode().lstrip()
    decoder=json.JSONDecoder()
    selected=[]
    while text:
        node,end=decoder.raw_decode(text)
        text=text[end:].lstrip()
        if node['kind']=='CXXMethodDecl' and node['name']=='Parse':selected.append(node)
    fn,=selected
    assert fn['loc']['file']==str(source) and fn['loc']['line']==87
    def visit(n):
        yield n
        for child in n.get('inner',[]):yield from visit(child)
    def getname(n):
        if n.get('kind')=='MemberExpr':return n['name']
        if n.get('kind')=='DeclRefExpr':return n['referencedDecl']['name']
        only,=n['inner']
        return getname(only)
    lines=source.read_bytes()
    def position(n):
        loc=n['range']['begin']
        loc=loc.get('expansionLoc',loc)
        return lines.count(b'\n',0,loc['offset'])+1
    children=list(visit(fn))
    labels={n['declId']:n['name'] for n in children if n.get('kind')=='LabelStmt'}
    calls=sorted([n['kind'],getname(n['inner'][0]),position(n)] for n in children if n.get('kind') in ['CXXMemberCallExpr','CallExpr'])
    branches=Counter(n.get('kind') for n in children if n.get('kind') in ['CaseStmt','DefaultStmt','SwitchStmt'])
    jumps=sorted(labels[n['targetLabelDeclId']] for n in children if n.get('kind')=='GotoStmt')
    return dict(calls=calls,jumps=jumps,labels=sorted(labels.values()),branches=branches)


def observed(tree):
    fn,=[n for n in kind(tree,'FunctionDefinition') if ident(n['id'])=='Parse' and pos(n)[0]==str(source)]
    calls,labels,jumps=[],[],[]
    branches=Counter()
    for n in walk(fn):
        meta=n.get('_meta',{})
        c=meta.get('clang',{}).get('kind')
        if n['type']=='CallExpression' and c in ['CXXMemberCallExpr','CallExpr']:
            assert pos(n)[0]==str(source)
            calls.append([c,name(n['callee']),pos(n)[1]])
        if n['type']=='Noop' and c=='GotoStmt':jumps.append(meta['goto'])
        if n['type']=='LabeledStatement' and c=='LabelStmt':labels.append(ident(n['label']))
        if n['type']=='SwitchStatement':branches['SwitchStmt']+=1
        if n['type'] in ['CaseClause','LabeledStatement'] and c in ['CaseStmt','DefaultStmt']:
            if n['type']=='LabeledStatement' and not meta.get('clangNestedSwitchLabel'):continue
            if n['type']=='CaseClause' and meta.get('clangSwitchPrefix'):continue
            branches[c]+=1
    return dict(calls=sorted(calls),jumps=sorted(jumps),labels=sorted(labels),branches=branches)


def run(label):
    expected=reference()
    if (HERE/'switch-reference.json').exists():
        assert expected==json.loads((HERE/'switch-reference.json').read_bytes())
    else:
        (HERE/'switch-reference.json').write_text(json.dumps(expected,indent=2)+'\n')
    if label=='reference':
        print('Clang',len(expected['calls']),len(expected['jumps']),len(expected['labels']),expected['branches'])
        return
    if label.startswith('probe-'):
        path=HERE/(label+'.json')
        subprocess.run(['node','--import','tsx','src/main.ts','--language','c-cpp','--dumpAST',
            '--sourcePath',str(source),'--compileCommands',str(db),'--report',str(path)],cwd=ROOT/'engine',check=True)
        tree=json.loads(path.read_bytes())
    else:
        path=D/label/'abseil'/(entry+'.json.zst')
        tree=json.loads(zstd.decompress(path.read_bytes()))
    diag=tree['_meta']['clangBackend']['unsupported']
    verify_input(tree,dict(entryId=entry,language='cpp',conversionDiagnostics=diag),record,db)
    actual=observed(tree)
    out=dict(entry=entry,actual=actual,diagnostics=diag,match=actual==expected,reference_sha256=sha256((HERE/'switch-reference.json').read_bytes()).hexdigest())
    (HERE/('switch-'+label+'.json')).write_text(json.dumps(out,indent=2)+'\n')
    for key,n in actual.items():
        print(key,len(n),'match',n==expected[key])
    if actual!=expected:
        a=Counter(tuple(x) for x in actual['calls'])
        b=Counter(tuple(x) for x in expected['calls'])
        print('missing examples',list((b-a).items())[:4],'extra examples',list((a-b).items())[:4])
        raise AssertionError('Clang and UAST differ')

if __name__=='__main__':
    run(sys.argv[1])
