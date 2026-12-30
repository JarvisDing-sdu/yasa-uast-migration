"""Save the two C switch examples and the three compile-time call sites for manual audit."""
import argparse
from collections import Counter
from compression import zstd
from pathlib import Path
import json
import subprocess
from scope import verify, save, obj, sha
from inspect_trees import batch_file
from clang_reference import raw_nodes,stream_json
from project import nodes


def nested(function):
    out=[]
    def walk(d,switched=False,top=False):
        k=d.get('kind','')
        children=d.get('inner',[])
        if k=='SwitchStmt':
            for a in children[-1].get('inner',[]):
                walk(a,True,True)
            return
        if k=='CaseStmt' and switched and not top:
            literals=[int(y['value']) for y in raw_nodes(children[0]) if y.get('kind')=='IntegerLiteral']
            assert len(literals)==1
            out.append(literals[0])
        for y in children:walk(y,switched,top and k=='CaseStmt')
    walk(function)
    return out


def review(name,raw,tree):
    if name=='openal':
        asserts=[(n,d) for n in raw_nodes(raw) if n.get('kind')=='DeclStmt'
                 for d in n.get('inner',[]) if d.get('kind')=='StaticAssertDecl']
        hits=[]
        for stmt,a in asserts:
            calls=[x for x in raw_nodes(a) if x.get('kind')=='CallExpr']
            defs=[(d.get('referencedDecl') or {}).get('name') for c in calls for d in raw_nodes(c['inner'][0])
                  if d.get('kind')=='DeclRefExpr']
            if defs==['size','size']:hits.append(stmt['range']['begin']['line'])
        assert hits==[821,822,823]
        return dict(staticAssertLines=hits,explicitCalls=2*len(hits),groups=len(hits))
    selected=[x for x in nodes(tree) if x.get('type')=='FunctionDefinition' and
              (x.get('id') or {}).get('name')==raw['name']]
    assert len(selected)==1
    labels=[x['_meta']['clangCaseTest']['value'] for x in nodes(selected[0]) if (x.get('_meta') or {}).get('clangNestedSwitchLabel')]
    actual=tree['_meta']['clangBackend']['unsupported']
    assert actual['nested_switch_label_control_flow']==len(labels)
    reference=nested(raw)
    all_labels=[next(int(y['value']) for y in raw_nodes(x['inner'][0]) if y.get('kind')=='IntegerLiteral')
                for x in raw_nodes(raw) if x.get('kind')=='CaseStmt']
    regular=[x['test']['value'] for x in nodes(selected[0]) if x.get('type')=='CaseClause' and x.get('test')]
    return dict(function=raw['name'],labels=labels,reference=reference,regular=regular,allLabels=all_labels,
                sameLabels=Counter(labels+regular)==Counter(all_labels),
                moved=sorted(set(reference)&set(regular)),
                diagnostics=actual,controlFlow='not verified')


def run(work,name):
    base=work/'receipts'/name
    scope,entries=verify(base)
    rows=obj(base/'manifest.json')['results']
    if name=='openal':
        row,=[r for r in rows if r['sourceFile'].endswith('/panning.cpp')]
        filter_name='InitHrtfPanning'
    else:
        row,=[r for r in rows if r['sourceFile'].endswith('.c') and r.get('conversionDiagnostics')]
        filter_name='tinfl_decompress'
    folder=base/'focus'
    folder.mkdir(exist_ok=True)
    key=row['entryId']
    entry=entries[key]
    args=entry['arguments']
    cmd=args[:-4]+['-fsyntax-only','-Xclang','-ast-dump=json','-Xclang','-ast-dump-filter','-Xclang',filter_name,args[-1]]
    p=subprocess.run(cmd,cwd=entry['directory'],check=True,capture_output=True,timeout=90)
    funcs=[x for x in stream_json(p.stdout.decode()) if x.get('kind')=='FunctionDecl' and x['name'].endswith(filter_name)
           and any(y.get('kind')=='CompoundStmt' for y in x.get('inner',[]))]
    assert len(funcs)==1
    data=batch_file(work,name,row)
    tree=json.loads(data)
    result=review(name,funcs[0],tree)
    decl=json.dumps(funcs[0],separators=(',',':')).encode()
    (folder/'declaration.json.zst').write_bytes(zstd.compress(decl,level=9))
    (folder/'batch.json.zst').write_bytes(zstd.compress(data,level=9))
    save(folder/'facts.json',dict(unit=key,command=cmd,exit=p.returncode,output=sha(p.stdout),raw=sha(decl),tree=sha(data),result=result))
    print(name,str(result)[:347],flush=True)


if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    a=p.parse_args()
    for name in ('libxmp','assimp','openal'):
        run(a.work.resolve(),name)
