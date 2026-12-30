"""Independent Clang replay on selected small translation units, checked by source line."""
from bisect import bisect_right
import json, re, subprocess, sys
from pathlib import Path
from reference import load, save, digest, room

# Frozen examples. A tag names a fact to check on the final tree, not a claim
# that the earlier UAST was missing the node. Engine-only fixes retain it.
witnesses=[
 ('dev','index-arithmetic-c','main.c',6,'ArraySubscriptExpr','MemberAccess',None),
 ('dev','arg-element-cpp','main.cpp',7,'UnaryOperator','UnaryExpression','postfix'),
 ('dev','ref-field-cpp','main.cpp',9,'VarDecl','VariableDeclaration','clangStorageReference'),
 ('dev','copy-aggregate-cpp','main.cpp',8,'CXXConstructExpr','NewExpression','copy'),
 ('move','return-and-write-c','main.c',2,'UnaryOperator','ReferenceExpression','address'),
 ('combo','ref-by-const-cpp','main.cpp',8,'VarDecl','VariableDeclaration','live'),
 ('combo','read-temporary-cpp','main.cpp',6,'VarDecl','VariableDeclaration','temporary'),
 ('combo','aggregate-assign-cpp','main.cpp',8,'CXXOperatorCallExpr','CallExpression','assignment'),
 ('combo','aggregate-return-cpp','main.cpp',3,'CXXConstructExpr','NewExpression','move'),
 ('combo','forward-slot-cpp','main.cpp',9,'CallExpr','CallExpression','slot'),
 ('units','field-refs_0','route.cpp',2,'ParmVarDecl','VariableDeclaration','struct-ref'),
 ('units','ref-result_0','select.cpp',6,'ArraySubscriptExpr','MemberAccess','variable'),
 ('units','ref-result_1','select.cpp',4,'ArraySubscriptExpr','MemberAccess','shift'),
]
def positions(text):
    offsets=[]; where=[]
    offset=0; current=''; row=0
    for raw in text.splitlines(keepends=True):
        part=raw.decode().rstrip()
        mark=re.match(r'^#\s+(\d+)\s+"([^"]+)"',part)
        offsets.append(offset)
        if mark:
            row=int(mark[1]);current=mark[2]
            where.append(None)
        else:
            where.append((current,row,part.strip()))
            row+=1
        offset+=len(raw)
    return offsets,where

def nodes(t,clang=False):
    if isinstance(t,list):
        for c in t:
            yield from nodes(c,clang)
    elif isinstance(t,dict):
        yield t
        if clang:
            yield from nodes(t.get('inner'),True)
        else:
            for k,v in t.items():
                if k not in ['_meta','loc']:
                    yield from nodes(v)

def match(doc,source,line,ast,kind):
    def same(n):
        meta=n.get('_meta',{})
        pos=meta.get('originalLocation',{})
        return (n.get('type')==kind and meta.get('clang',{}).get('kind')==ast and
                pos.get('sourcefile')==str(source) and pos.get('start',{}).get('line')==line)
    found=[n for n in nodes(doc) if same(n)]
    assert len(found)==1,(source,line,ast,kind,len(found))
    return found[0]

def validate(clang,converted,tag):
    meta=converted['_meta']
    if tag=='postfix':
        assert clang['isPostfix'] and clang['opcode']=='++' and converted['operator']=='++' and converted['isSuffix']
    if tag in ('copy','move'):
        assert clang['constructionKind']=='complete' and meta['clangTrivialCopy']==tag
        assert ('&&' in clang['ctorType']['qualType'])==(tag=='move')
    if tag=='address':
        assert clang['opcode']=='&' and converted['argument']['property']['operator']=='+'
    if tag in ('live','temporary','clangStorageReference'):
        kinds=[n.get('kind') for n in nodes(clang,True)]
        assert ('MaterializeTemporaryExpr' in kinds)==(tag=='temporary')
        assert bool(meta.get('clangStorageReference'))==(tag!='temporary')
    if tag=='assignment':
        assert meta['clangSameUnitMethod']==converted['callee']['_meta']['clangDirectMethod']
        assert converted['callee']['property']['name']=='operator='
    if tag=='slot':
        assert clang['valueCategory']=='lvalue' and meta['clangArrayResult']==dict(base=0,index=1)
    if tag=='struct-ref':
        assert clang['type']['qualType']=='Box &' and converted['varType']['_meta']['clangReference']=='lvalue'
    if tag in ('shift','variable'):
        assert converted['computed'] and (converted['property'].get('operator')=='+')==(tag=='shift')
    if tag is None:
        assert converted['computed'] and converted['property']['operator']=='+'

def facts(n):
    m=n['_meta']
    return {k:v for k,v in m.items() if k in ('clangTrivialCopy','clangStorageReference','clangArrayResult',
            'reference','clangSameUnitMethod','clangReadOnlyLvalue')}

def compare(base,first,last,output,w):
    group,case,name,line,kind,target,tag=w
    stem=case+'-'+name
    dest=output/stem
    dest.mkdir()
    file=name+'.tree.json' if group=='units' else 'tree.json'
    before=first/case/file
    after=last/case/file
    initial,final=map(load,(before,after))
    old,new=[n['_meta']['compilerDump'] for n in (initial,final)]
    for k in ('entryId','sourceFile','argv','directory'):
        assert old[k]==new[k]
    src=Path(new['sourceFile'])
    assert src.name==name and src.parent.is_relative_to(base)
    plan=load(base/group/'plan.json')['cases'][case]
    assert digest(src)==(plan['files'][name] if group=='units' else plan['sha'])
    driver,std,*rest=new['argv']
    assert driver in ('clang','clang++') and std in ('-std=c11','-std=c++17')
    assert rest[-2:]==['-c',str(src)] and rest[:-2] in ([],['-DOFFSET=0'],['-DOFFSET=1'])
    lang='c' if name.endswith('.c') else 'c++'
    raw=dest/('unit.i' if lang=='c' else 'unit.ii')
    ast=dest/'clang.json'
    args=[[driver,std,*rest[:-2],'-x',lang,'-E','-MD','-MF',str(dest/'unit.d'),'-MT','yasa',str(src),'-o',str(raw)],
          [driver,std,'-x','cpp-output' if lang=='c' else 'c++-cpp-output','-fsyntax-only','-Xclang','-ast-dump=json',str(raw)]]
    subprocess.run(args[0],check=True,cwd=src.parent,timeout=25)
    with ast.open('xb') as stream:
        subprocess.run(args[1],check=True,cwd=src.parent,stdout=stream,timeout=25)
    offsets,locations=positions(raw.read_bytes())
    found=[]
    for n in nodes(load(ast),True):
        if n.get('kind')!=kind:continue
        byte=n.get('range',{}).get('begin',{}).get('offset')
        if byte is None:continue
        index=bisect_right(offsets,byte)-1
        if locations[index] and locations[index][:2]==(str(src),line):
            found.append((n,index))
    assert len(found)==1,(w,len(found))
    clang,index=found[0]
    source=src.read_text().splitlines()[line-1].strip()
    assert source==locations[index][2],(w,locations[index])
    prev,now=[match(n,src,line,kind,target) for n in (initial,final)]
    validate(clang,now,tag)
    event=dict(case=case,file=name,line=line,text=source,expandedLine=index+1,kind=kind,type=target,
               before=facts(prev),after=facts(now),compilerType=clang.get('type',{}).get('qualType'),
               ctor=clang.get('ctorType',{}).get('qualType'),entryId=old['entryId'],argv=args,
               sha256={key:digest(p) for key,p in [('src',src),('raw',raw),('clang',ast),('before',before),('after',after)]})
    save(dest/'facts.json',event)
    return event

if __name__=='__main__':
    root,prefix,name=sys.argv[1:]
    root=Path(root).resolve()
    room(root)
    output=root/name
    output.mkdir()
    baselines=dict(dev='base',move='move0',combo='comb0',units='units0')
    rows=[compare(root,root/baselines[w[0]],root/(prefix+'-'+w[0]),output,w) for w in witnesses]
    save(output/'observations.json',rows)
    print(len(rows),'source/preprocessed/Clang/UAST alignments')

