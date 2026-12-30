"""Compare small source-derived expressions, including operand order and declaration links."""
import argparse
from compression import zstd
from pathlib import Path
import json
import re
import subprocess
from scope import PLAN, digest, obj, save, sha, sig
from samples import select_origin
from inspect_trees import batch_file
from project import nodes
from clang_reference import raw_nodes, FILTERS


def cexpr(x):
    k=x.get('kind')
    kids=x.get('inner',[])
    if k in ('ImplicitCastExpr','ConstantExpr','CStyleCastExpr','ParenExpr'):
        return cexpr(kids[0])
    if k=='CXXThisExpr':return 'this'
    if k=='IntegerLiteral':return int(x['value'])
    if k=='DeclRefExpr':return x['referencedDecl']['name']
    if k=='UnaryOperator':
        return [x['opcode']+('post' if x.get('isPostfix') else ''),cexpr(kids[0])]
    if k=='MemberExpr':return ['.',cexpr(kids[0]),x['name']]
    if k in ('CallExpr','ArraySubscriptExpr','ConditionalOperator','BinaryOperator','CompoundAssignOperator'):
        op={'CallExpr':'call','ArraySubscriptExpr':'[]','ConditionalOperator':'?:'}.get(k,x.get('opcode'))
        return [op,*map(cexpr,kids)]
    raise ValueError(k)


def uexpr(x):
    k=x['type']
    if k=='CastExpression':return uexpr(x['expression'])
    if k=='ThisExpression':return 'this'
    if k=='Literal':return x['value']
    if k=='Identifier':return x['name']
    if k=='UnaryExpression':return [x['operator']+('post' if x.get('isSuffix') else ''),uexpr(x['argument'])]
    if k=='DereferenceExpression':return ['*',uexpr(x['argument'])]
    if k=='MemberAccess':return ['[]' if x.get('computed') else '.',uexpr(x['object']),uexpr(x['property'])]
    if k in ('BinaryExpression','AssignmentExpression'):return [x['operator'],uexpr(x['left']),uexpr(x['right'])]
    if k=='ConditionalExpression':return ['?:',uexpr(x['test']),uexpr(x['consequent']),uexpr(x['alternative'])]
    if k=='CallExpression':return ['call',uexpr(x['callee']),*map(uexpr,x['arguments'])]
    raise ValueError(k)


def expectation(name):
    pos=['.','m','pos']
    dec=['--post','n']
    if name=='CAN_READ':return [['?:',['>=',pos,0],['-',['.','m','size'],pos],0]]
    if name=='mgetc':return [['>=',['call','CAN_READ','m'],1],['*',['+',['.','m','start'],['++post',pos]]],['-',1]]
    if name in ('uc2s_array','sc2s_array'):
        src=['[]','src','i']
        data=['-',src,128] if name.startswith('u') else src
        return [0,['<','i','count'],['++post','i'],['=',['[]','dest','i'],['<<',data,8]]]
    if name=='H5VM_vector_inc':return [dec,['+=',['*',['++post','v1']],['*',['++post','v2']]]]
    if name=='H5VM_vector_reduce_product':return [1,dec,['*=','ret_value',['*',['++post','v']]],'ret_value']
    if name=='maxi':return [['?:',['>','a','b'],'a','b']]
    if name=='mini':return [['?:',['>','a','b'],'b','a']]
    if name=='clampi':return [['call','mini','max',['call','maxi','min','val']]]
    if name=='Square':return [['*','inV','inV']]
    if name=='Cubed':return [['*',['*','inV','inV'],'inV']]
    if name=='operator[]':return ['i',[[i,['.','this',s]] for i,s in enumerate('rgba')]]
    raise ValueError(name)


def cproj(name,d):
    query=lambda kind:[x for x in raw_nodes(d) if x.get('kind')==kind]
    returns=[cexpr(x['inner'][0]) for x in query('ReturnStmt')]
    if name=='mgetc':
        stmt,=query('IfStmt')
        assert stmt['inner'][1]['kind']=='ReturnStmt'
        return [cexpr(stmt['inner'][0]),*returns]
    if name in ('uc2s_array','sc2s_array'):
        loop,=query('ForStmt')
        start,_,test,update,body=loop['inner']
        write,=[x for x in raw_nodes(body) if x.get('opcode')=='=']
        return [cexpr(start['inner'][0]['inner'][0]),cexpr(test),cexpr(update),cexpr(write)]
    if name in ('H5VM_vector_inc','H5VM_vector_reduce_product'):
        loop,=query('WhileStmt')
        pair=[cexpr(x) for x in loop['inner']]
        if name=='H5VM_vector_inc':return pair
        var,=[z for z in query('VarDecl') if z['name']=='ret_value']
        return [cexpr(var['inner'][0]),*pair,*returns]
    if name=='operator[]':
        switch,=query('SwitchStmt')
        return [cexpr(switch['inner'][0]),[[cexpr(y['inner'][0]),cexpr(y['inner'][1]['inner'][0])] for y in query('CaseStmt')]]
    return returns


def uproj(name,d):
    query=lambda kind:[x for x in nodes(d['body']) if x.get('type')==kind]
    returns=[uexpr(x['argument']) for x in query('ReturnStatement')]
    if name=='mgetc':
        stmt,=query('IfStatement')
        assert stmt['consequent']['type']=='ReturnStatement'
        return [uexpr(stmt['test']),*returns]
    if name in ('uc2s_array','sc2s_array'):
        loop,=query('ForStatement')
        var,=query('VariableDeclaration')
        write,=query('AssignmentExpression')
        assert var['id']['name']=='i' and any(write is z for z in nodes(loop['body']))
        return [uexpr(var['init']),uexpr(loop['test']),uexpr(loop['update']),uexpr(write)]
    if name in ('H5VM_vector_inc','H5VM_vector_reduce_product'):
        loop,=[x for x in query('WhileStatement') if x['test']['type']=='UnaryExpression']
        write,=[x for x in nodes(loop['body']) if x.get('type')=='AssignmentExpression']
        assert not loop['isPostTest']
        pair=[uexpr(loop['test']),uexpr(write)]
        if name=='H5VM_vector_inc':return pair
        var,=[x for x in query('VariableDeclaration') if x['id']['name']=='ret_value']
        return [uexpr(var['init']),*pair,*returns]
    if name=='operator[]':
        switch,=query('SwitchStatement')
        items=[]
        for clause in query('CaseClause'):
            if clause.get('test') is not None:
                ret,=[x for x in nodes(clause['body']) if x.get('type')=='ReturnStatement']
                items.append([uexpr(clause['test']),uexpr(ret['argument'])])
        return [uexpr(switch['discriminant']),items]
    return returns


def bindings(d,funcs):
    params={x['id']['name']:x['id']['_meta']['clang']['id'] for x in d.get('parameters',[])}
    result=[]
    for x in nodes(d['body']):
        meta=x.get('_meta') or {}
        if x.get('type')=='Identifier' and (meta.get('clang') or {}).get('kind')=='DeclRefExpr' and x.get('name') in params:
            result.append(['param',x['name'],meta.get('clangDeclarationId')==params[x['name']]])
        if x.get('type')=='CallExpression':
            target=x['callee']['name']
            result.append(['call',target,x['callee']['_meta'].get('clangDeclarationId') in funcs.get(target,[])])
    return result


def relevant(tree,name,root):
    origin=(root/PLAN[name]['origin']).resolve()
    wanted={k.rsplit('::',1)[-1] for k in FILTERS[name]}
    chosen=[]
    for x in nodes(tree):
        if x.get('type')!='FunctionDefinition' or (x.get('id') or {}).get('name') not in wanted:continue
        m=x.get('_meta') or {}
        file=(m.get('originalLocation') or {}).get('sourcefile')
        if file and Path(file).resolve()==origin:
            chosen.append(x)
    return chosen


def recalc(name,folder,defs):
    catalog=obj(folder/'raw.json')
    wanted={s.rsplit('::',1)[-1] for s in FILTERS[name]}
    result=[]
    funcs={}
    for d in defs:
        funcs.setdefault(d['id']['name'],[]).append(d['_meta']['clang']['id'])
    for i,call in enumerate(catalog['calls'][1:],1):
        blob=zstd.decompress((folder/f'clang-{i}.json.zst').read_bytes())
        assert sha(blob)==call['keptSHA']
        for x in json.loads(blob):
            if x.get('name') not in wanted:continue
            if x['kind']=='FunctionTemplateDecl':
                x=next(c for c in x['inner'] if c['kind']=='FunctionDecl' and c['type']['qualType']=='T (T)')
            fn=x['name']
            expected=expectation(fn)
            raw=cproj(fn,x)
            assert raw==expected,(name,fn,raw,expected)
            t=x['type']['qualType']
            matches=[d for d in defs if d['id']['name']==fn and d['_meta']['clang'].get('type')==t]
            checks=[]
            for d in matches:
                links=bindings(d,funcs)
                seen=uproj(fn,d)
                checks.append(dict(line=d['_meta']['originalLocation']['start']['line'],projection=seen,links=links,
                    satisfied=bool(seen==expected and links and all(ok for _,_,ok in links))))
            result.append(dict(name=fn,type=t,sourceLine=x['loc']['line'],expected=expected,clang=raw,checks=checks,
                               status='missing' if not checks else 'pass' if len(checks)==1 and checks[0]['satisfied'] else 'review'))
    return result


def run(work,name):
    target=work/'receipts'/name
    folder=target/'anchor'
    key,cmd,root,compiler=select_origin(target,name)
    base=target/'compat' if name=='jolt' else target
    version='jolt-compat' if name=='jolt' else name
    row=next(x for x in obj(base/'manifest.json')['results'] if x['entryId']==key)
    raw=batch_file(work,version,row)
    assert sha(raw)==obj(base/'export.json')['outputs'][key][1]
    (folder/'batch.json.zst').write_bytes(zstd.compress(raw,level=8))
    defs=relevant(json.loads(raw),name,root)
    data=json.dumps(defs,separators=(',',':')).encode()
    (folder/'uast.json.zst').write_bytes(zstd.compress(data,level=8))
    result=recalc(name,folder,defs)
    save(folder/'facts.json',dict(unit=key,tree=sha(raw),excerpt=sha(data),facts=result))
    for r in result:
        print(name,r['name'],r['type'],r['status'],str(r['checks'])[:315] if r['status']=='review' else '',flush=True)
    if name=='assimp':
        for case in ('component1','component3'):
            control=target/'samples'/case/'auto/control'
            defs=relevant(json.loads(zstd.decompress((control/'uast.json.zst').read_bytes())),name,root)
            facts=recalc(name,folder,defs)
            save(folder/(case+'-facts.json'),facts)
            print('wrapper',case,[(r['type'],r['status']) for r in facts])


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('names',nargs='+',choices=PLAN)
    a=p.parse_args()
    for n in a.names:
        run(a.work.resolve(),n)
