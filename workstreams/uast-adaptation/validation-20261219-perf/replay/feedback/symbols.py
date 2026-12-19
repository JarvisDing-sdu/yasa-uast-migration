"""Compare declared symbols and observable arguments, retaining unmatched cases."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import os
import sys
import methods
from events import D, sha, entry_id, verify_input, zstd, pos, name
from look import walk

SELECTED='--selected' in sys.argv
if SELECTED:sys.argv.remove('--selected')
RESOLVED='--expressions' in sys.argv or SELECTED
if '--expressions' in sys.argv:sys.argv.remove('--expressions')
methods.PLUGIN='selected' if SELECTED else 'resolved' if RESOLVED else 'symbols'
HERE = D/methods.PLUGIN
if not __debug__: raise RuntimeError('run with assertions enabled')


def reference(r):
    obj=methods.reference(r)
    for info in obj['functions'].values():
        info[2]=[[ty,line,*json.loads(value)] for ty,line,value in info[2] if value]
    return obj


def run(phase,p):
    HERE.mkdir(exist_ok=True)
    db=D/(p+'-build')/'compile_commands.json'
    selected={entry_id(r):r for r in json.loads(db.read_bytes())}
    f=HERE/('reference-'+p+'.json')
    if phase=='reference':
        if f.exists():
            data=json.loads(f.read_bytes())
            assert set(data)==set(selected)
            assert all(data[k]['source']==sha(Path(row['file']).read_bytes()) for k,row in selected.items())
            print('previous reference',p,len(data),flush=True)
            return
        with ThreadPoolExecutor(max_workers=3) as pool:
            refs=dict(zip(selected,pool.map(reference,selected.values())))
        f.write_text(json.dumps(refs,separators=(',',':'))+'\n')
        print(p,len(selected),sum(len(t['functions']) for t in refs.values()),'definitions',
              sum(len(r[2]) for t in refs.values() for r in t['functions'].values()),'calls',flush=True)
    else:
        refs=json.loads(f.read_bytes())
        assert set(refs)==set(selected)
        compare(phase,p,db,selected,refs)


if __name__=='__main__' and sys.argv[1]=='reference':
    for project in sys.argv[2:]:
        run('reference',project)
    sys.exit()


def operand(n):
    if not isinstance(n,dict): return ''
    ty=n.get('type')
    ck=n.get('_meta',{}).get('clang',{}).get('kind')
    if ty=='Identifier' and ck in ('DeclRefExpr','BindingDecl') and n.get('name'):
        return 'id:'+n['name']
    if ty=='ThisExpression':return 'this'
    if ty=='MemberAccess' and not n.get('computed') and name(n):
        base=operand(n['object'])
        if base:return base+'.'+name(n)
    if ty=='Literal' and ck=='IntegerLiteral' and type(n.get('value')) is int and 0<=n['value']<(1<<31):
        return 'int:'+str(n['value'])
    if ty=='Literal' and ck=='CXXBoolLiteralExpr' and type(n.get('value')) is bool:
        return 'true' if n['value'] else 'false'
    if ty=='CallExpression' and ck in ('CallExpr','CXXMemberCallExpr','CXXOperatorCallExpr','UserDefinedLiteral'):
        target,_,_=parts(n,ck)
        if target!='@':return 'call:'+target
    return ''


def parts(n,ck):
    c=n['callee']
    kind=c['type']
    function=(name(c) or '@') if kind in ('Identifier','MemberAccess') and not c.get('computed') else '@'
    args=n['arguments']
    if ck=='CXXOperatorCallExpr':
        if kind=='MemberAccess' and function.startswith('operator') and not c.get('computed'):
            args=[c['object'],*args]
        elif not function.startswith('operator') and '(lambda at ' in c.get('_meta',{}).get('clang',{}).get('type',''):
            # The object expression is the callee; a method taking a lambda
            # argument can contain the same text in its signature.
            return 'operator()', [c,*args], None
    return function,args,c


def collect_calls(n,links):
    if isinstance(n,list):
        for item in n:yield from collect_calls(item,links)
    if not isinstance(n,dict):return
    meta=n.get('_meta',{})
    ck=meta.get('clang',{}).get('kind')
    ty=n.get('type')
    if ty in ('FunctionDefinition','LambdaExpression','FunctionExpression'):
        yield from collect_calls(meta.get('clangCaptureInitializers'),links)
        return
    if ty=='CallExpression':
        if RESOLVED and ck=='CXXRewrittenBinaryOperator':
            ck=meta.get('clangRewrittenComparison',{}).get('semanticKind',ck)
        if ck in ('UnaryExprOrTypeTraitExpr','CXXNoexceptExpr'):return
        if ck in ('CallExpr','CXXOperatorCallExpr','CXXMemberCallExpr','UserDefinedLiteral'):
            function,args,callee=parts(n,ck)
            link=''
            if callee:
                prop=callee.get('property') or callee
                key=prop.get('_meta',{}).get('clangDeclarationId')
                explicit=meta.get('clangSameUnitMethod') or callee.get('_meta',{}).get('clangDirectMethod')
                link=explicit or links.get(key,'')
                if explicit and key in links and explicit!=links[key]:
                    link='conflict '+explicit+' '+links[key]
            yield [ck,pos(n)[1],function,link,[operand(a) for a in args]]
    for k,v in n.items():
        if k not in ('_meta','loc','parent') and isinstance(v,(dict,list)):yield from collect_calls(v,links)


def pair(left,right,totals):
    def group(rows):
        buckets=defaultdict(list)
        for kind,line,label,symbol,argv,*detail in rows:
            buckets[kind,line,label,len(argv)].append((symbol,argv))
        return buckets
    a,b=group(left),group(right)
    totals['calls']+=len(left)
    totals['extracted']+=len(right)
    totals['referenceSymbols']+=sum(bool(r[3]) for r in left)
    totals['argumentSlots']+=sum(len(r[4]) for r in left)
    totals['referenceOperands']+=sum(bool(tok) for r in left for tok in r[4])
    errors=[]
    for k in sorted(a.keys()|b.keys()):
        x,y=a[k],b[k]
        totals['aligned']+=min(len(x),len(y))
        if len(x)!=len(y):
            totals['lost']+=max(0,len(x)-len(y))
            totals['extra']+=max(0,len(y)-len(x))
            errors.append(['shape',k,x,y])
            continue
        if len(x)!=1:
            totals['repeated']+=len(x)
            if Counter((f,tuple(v)) for f,v in x)==Counter((f,tuple(v)) for f,v in y):
                totals['repeatedEqual']+=len(x)
            continue
        totals['unique']+=1
        (f,s),(g,t)=x[0],y[0]
        if f and g:
            totals['symbolChecked']+=1
            if f!=g:
                totals['symbolDifferent']+=1
                errors.append(['symbol',k,f,g])
        checked=[]
        for i,(want,got) in enumerate(zip(s,t)):
            if not want or not got:continue
            totals['operandChecked']+=1
            checked.append(want)
            if want!=got:
                totals['operandDifferent']+=1
                errors.append(['operand',k,i,want,got])
        if len(set(checked))>=2:totals['distinguishable']+=1
        if len(checked)==len(s) and s:totals['allOperandsChecked']+=1
    return errors


def compare(phase,p,db,selected,refs):
    target=HERE/(phase+'-'+p+'.json')
    assert not target.exists()
    folder=D/phase/p
    rows={r['entryId']:r for r in json.loads((folder/'manifest.json').read_bytes())['results']}
    assert set(rows)==set(selected)
    results={}
    overall=Counter()
    for key,record in selected.items():
        row=rows[key]
        assert refs[key]['source']==sha(Path(record['file']).read_bytes())
        filename=folder/row['output']
        raw=filename.read_bytes() if filename.exists() else zstd.decompress(filename.with_suffix('.json.zst').read_bytes())
        tree=json.loads(raw)
        verify_input(tree,row,record,db)
        expected=refs[key]['functions']
        defs=defaultdict(list)
        links={}
        for node in walk(tree):
            m=node.get('_meta',{}).get('clang',{})
            if not isinstance(m,dict):continue
            symbol=m.get('mangledName')
            if not symbol:continue
            if m.get('id') and m['kind'] in ('FunctionDecl','CXXMethodDecl','CXXConversionDecl'):
                assert m['id'] not in links or links[m['id']]==symbol
                links[m['id']]=symbol
            if symbol in expected and node['type']=='FunctionDefinition' and node.get('body'):
                defs[symbol].append(node['body'])
        totals=Counter(definitions=len(expected))
        errors={}
        for fn,(line,what,reference_calls) in expected.items():
            bodies=defs[fn]
            if len(bodies)==1:
                totals['found']+=1
                got=list(collect_calls(bodies[0],links))
            else:got=[]
            problems=pair(reference_calls,got,totals)
            if len(bodies)!=1:problems.append(['definition',what,line,len(bodies)])
            if problems:errors[fn]=problems
        results[key]=dict(file=Path(record['file']).relative_to(D).as_posix(),language=row['language'],
                          reference=refs[key]['digest'],raw=sha(raw),counts=totals,errors=errors)
        overall.update(totals)
        del tree,raw,defs
    target.write_text(json.dumps(results,separators=(',',':'))+'\n')
    print(phase,p,len(results),'TUs',dict(overall),flush=True)


if __name__=='__main__':
    for p in sys.argv[2:]:run(sys.argv[1],p)
