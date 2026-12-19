"""Compare the explicit primary-file C++ definitions specified in methods.md."""
import json, os, shlex, subprocess, sys
from pathlib import Path
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from events import sha, D, entry_id, verify_input, zstd, pos, name
from look import walk

CALLS='--calls' in sys.argv
RECEIVERS='--receivers' in sys.argv
CHECKED='--checked' in sys.argv
if CHECKED:sys.argv.remove('--checked')
BINDINGS='--bindings' in sys.argv or CALLS
DETAIL='--details' in sys.argv or BINDINGS
PLUGIN='calls' if CALLS else 'bindings' if BINDINGS else 'details' if DETAIL else 'methods'
OUT=D/('method-'+PLUGIN if DETAIL else 'methods')
if not __debug__:raise RuntimeError('assertions disabled')

def reference(r):
    args=list(r.get('arguments') or shlex.split(r['command']))
    assert Path(args[0]).samefile(os.environ['CXX'])
    if '-o' in args:
        i=args.index('-o')
        del args[i:i+2]
    args.remove('-c')
    args+=['-fsyntax-only','-Xclang','-load','-Xclang',str(D/f'clang-{PLUGIN}.so'),
           '-Xclang','-add-plugin','-Xclang','source-methods']
    proc=subprocess.run(args,cwd=r['directory'],capture_output=True)
    if proc.returncode:
        print(r['file'],proc.returncode,proc.stderr.decode()[:650],flush=True)
        proc.check_returncode()
    lines=proc.stdout.decode().splitlines()
    assert lines[0]=='METHODS1'
    fns={}
    for line in lines[1:]:
        ty,where,val,*rest=line.split('\t')
        if ty=='function':
            assert val and val not in fns,(r['file'],val,rest)
            events=fns[val]=[int(where),rest[0],[]]
        else:
            events[2].append([ty,int(where),val])
    return dict(source=sha(Path(r['file']).read_bytes()),functions=fns,digest=sha(proc.stdout),stderr=proc.stderr.decode())

def run(mode,p):
    OUT.mkdir(exist_ok=True)
    db=D/(p+'-build')/'compile_commands.json'
    selected={entry_id(r):r for r in json.loads(db.read_bytes()) if r['file'].endswith(('.cc','.cpp','.cxx','.C','.cp','.c++','.CPP'))}
    assert selected
    f=OUT/('reference-'+p+'.json')
    if mode=='reference':
        assert not f.exists()
        with ThreadPoolExecutor(max_workers=3) as pool:
            expected=dict(zip(selected,pool.map(reference,selected.values())))
        f.write_text(json.dumps(expected,separators=(',',':'))+'\n')
        print(p,len(selected),sum(len(t['functions']) for t in expected.values()),'functions',flush=True)
    else:
        expected=json.loads(f.read_bytes())
        assert set(expected)==set(selected)
        compare(mode,p,db,selected,expected)




def call_name(n,token,diagnostics):
    callee=n['callee']
    kind=callee['type']
    function=name(callee) if kind in ('Identifier','MemberAccess') and not callee.get('computed') else '@'
    args=n['arguments']
    missing=[i for i,arg in enumerate(args) if not arg or arg.get('type')=='Noop']
    if missing:diagnostics.append([pos(n)[1],token,function,missing])
    count=len(args)
    if token=='CXXOperatorCallExpr':
        if kind=='MemberAccess' and (callee.get('_meta',{}).get('clangDirectMethod') or
                                    (RECEIVERS and function=='operator[]')):
            assert callee.get('object',{}).get('type') not in ('Noop',None) and not callee['computed']
            assert callee['property']['type']=='Identifier'
            if function=='operator[]':assert count==1
            count+=1
        elif (not CHECKED or not function.startswith('operator')) and '(lambda at ' in callee.get('_meta',{}).get('clang',{}).get('type',''):
            count+=1
            function='operator()'
    return f'{function}/{count}'


def events(n,diagnostics):
    """Do not descend into a nested function; it has its own execution context."""
    if isinstance(n,list):
        for el in n:yield from events(el,diagnostics)
    if not isinstance(n,dict):return
    ty=n.get('type')
    if ty in ('FunctionDefinition','LambdaExpression','FunctionExpression'):
        if DETAIL:yield from events(n.get('_meta',{}).get('clangCaptureInitializers'),diagnostics)
        return
    meta=n.get('_meta',{})
    ck=meta.get('clang',{}).get('kind')
    token=''
    if ty=='CallExpression' and ck in ('CallExpr','CXXOperatorCallExpr','CXXMemberCallExpr','UserDefinedLiteral'):
        token=ck
    if ty=='CallExpression' and ck in ('UnaryExprOrTypeTraitExpr','CXXNoexceptExpr'):return
    if ty=='ConditionalExpression' and ck=='ConditionalOperator':token=ck
    if ty=='Noop' and ck=='GotoStmt':token=ck
    if ty=='LabeledStatement' and ck=='LabelStmt':token=ck
    if ty in ('LabeledStatement','CaseClause') and ck in ('CaseStmt','DefaultStmt') and not meta.get('clangSwitchPrefix'):token=ck
    if ty=='WhileStatement' and ck=='DoStmt':token=ck
    if ty=='RangeStatement' and ck=='CXXForRangeStmt':token=ck
    if DETAIL:
        if ty=='ForStatement' and ck=='CXXForRangeStmt':token=ck
        if ty=='LabeledStatement' and ck in ('CaseStmt','DefaultStmt') and not meta.get('clangNestedSwitchLabel'):token=''
        if ck=='CXXRewrittenBinaryOperator' and meta.get('clangRewrittenComparison',{}).get('semanticKind')=='CXXOperatorCallExpr':
            token='CXXOperatorCallExpr'
    if ty in ('IfStatement','WhileStatement','ForStatement','ReturnStatement','SwitchStatement',
               'BreakStatement','ContinueStatement') and ck==ty.replace('Statement','Stmt'):token=ck
    if token:
        if CALLS:
            yield token,pos(n)[1],call_name(n,token,diagnostics) if ty=='CallExpression' else ''
        else:
            yield token,pos(n)[1]
    for k,el in n.items():
        if k not in ('loc','_meta','parent'):yield from events(el,diagnostics)


def compare(mode,p,db,selected,expected):
    directory=D/mode/p
    rows={r['entryId']:r for r in json.loads((directory/'manifest.json').read_bytes())['results'] if r['language']=='cpp'}
    assert set(selected)==set(rows)
    out={}
    for key,r in selected.items():
        row=rows[key]
        assert expected[key]['source']==sha(Path(r['file']).read_bytes())
        f=directory/row['output']
        raw=f.read_bytes() if f.exists() else zstd.decompress(f.with_suffix('.json.zst').read_bytes())
        doc=json.loads(raw)
        verify_input(doc,row,r,db)
        reference=expected[key]['functions']
        found={}
        for n in walk(doc):
            if n.get('type')!='FunctionDefinition' or not n.get('body'):continue
            name=n.get('_meta',{}).get('clang',{}).get('mangledName')
            if name in reference:found.setdefault(name,[]).append(n)
        diff=[]
        counts=Counter()
        got=Counter()
        common=Counter()
        placeholders=[]
        for sym,(line,fn,keys) in reference.items():
            left=Counter((a,b,c) if CALLS else (a,b) for a,b,c in keys)
            candidates=found.get(sym,[])
            findings=[]
            right=Counter(events(candidates[0]['body'],findings)) if len(candidates)==1 else Counter()
            if findings:placeholders.append([sym,findings])
            counts.update(k[0] for k in left.elements())
            got.update(k[0] for k in right.elements())
            common.update(k[0] for k in (left & right).elements())
            if left!=right or len(candidates)!=1:
                diff.append(dict(fn=fn,line=line,sym=sym,n=len(candidates),
                            missing=sorted((left-right).elements()),added=sorted((right-left).elements())))
        out[key]=dict(file=Path(r['file']).relative_to(D).as_posix(),partial=bool(row['conversionDiagnostics']),
            functions=len(reference),found=sum(len(fs)==1 for fs in found.values()),diff=diff,
            reference=counts,actual=got,common=common,raw=sha(raw))
        if CALLS:out[key]['placeholderArguments']=placeholders
        del doc,raw,found
    folder=D/'call-checked' if CHECKED else D/'call-receivers' if RECEIVERS else OUT
    folder.mkdir(exist_ok=True)
    target=folder/(mode+'-'+p+'.json')
    assert not target.exists()
    target.write_text(json.dumps(out,separators=(',',':'))+'\n')
    print(mode,p,len(out),'functions',sum(i['functions'] for i in out.values()),'no single match',sum(i['functions']-i['found'] for i in out.values()),'different',sum(len(i['diff']) for i in out.values()),'missing',sum(len(d['missing']) for i in out.values() for d in i['diff']),'additional',sum(len(d['added']) for i in out.values() for d in i['diff']),flush=True)

if __name__=='__main__':
    if RECEIVERS:
        assert CALLS and 'reference' not in sys.argv
        sys.argv.remove('--receivers')
    if DETAIL:sys.argv.remove('--'+PLUGIN)
    for p in sys.argv[2:]:run(sys.argv[1],p)
