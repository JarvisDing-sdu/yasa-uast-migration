"""Independent compiler-to-UAST comparisons for C parameters and block-local declarations."""
import json,sys
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
from pathlib import Path
from events import D,sha,reference,entry_id,verify_input,operations,pos,zstd,kind,name
if not __debug__:raise RuntimeError('enable assertions')
out=D/'locals'
def data_for(p):
    db=D/(p+'-build')/'compile_commands.json'
    rows={entry_id(row):row for row in json.loads(db.read_bytes()) if row['file'].endswith('.c')}
    assert rows
    return db,rows

def extract(item):
    k,row=item
    return k,reference(row,D/'clang-locals.so')

def write(file,data):
    with file.open('x') as f:json.dump(data,f,separators=(',',':'))

def probe(p):
    db,rows=data_for(p)
    with ThreadPoolExecutor(max_workers=3) as pool:
        data=dict(pool.map(extract,rows.items()))
    write(out/('reference-'+p+'.json'),data)
    print(p,len(data),sum(len(seq) for r in data.values() for seq in r['records'].values()),flush=True)

def local_usage(t,src):
    result=Counter()
    excluded=Counter()
    ambiguous=Counter()
    functions=set()
    for fn in kind(t,'FunctionDefinition'):
        if not fn.get('body') or pos(fn)[0]!=src:continue
        key=name(fn['id'])
        assert key and key not in functions
        functions.add(key)
        targets={}
        for decl in kind(fn,'VariableDeclaration'):
            clang=decl.get('_meta',{}).get('clang',{})
            if clang.get('kind') not in ('VarDecl','ParmVarDecl') or not clang.get('id'):continue
            ident=decl['id']
            label='parameter' if clang['kind']=='ParmVarDecl' else 'local'
            if pos(ident)[0]!=src:continue
            assert ident.get('_meta',{}).get('clangDeclarationId')==clang['id']
            targets[clang['id']]=(label,name(ident),pos(ident)[1])
        for n in operations(fn['body'],excluded):
            if n['type']!='Identifier':continue
            meta=n.get('_meta',{})
            decl=targets.get(meta.get('clangDeclarationId'))
            if not decl or meta.get('clang',{}).get('kind') in ('VarDecl','ParmVarDecl'):continue
            ck=meta.get('clang',{}).get('kind','')
            if ck!='DeclRefExpr':ambiguous[ck]+=1
            label,spelling,line=decl
            if pos(n)[0]!=src:
                excluded['outside-primary']+=1
                continue
            assert name(n)==spelling
            result[key,label,pos(n)[1],spelling+'/'+str(line)]+=1
    return functions,result,ambiguous,excluded

def signature(counts):
    return sha(json.dumps(sorted(counts.items()),separators=(',',':')).encode())

def compare(label,p):
    db,rows=data_for(p)
    src=D/label/p
    assert sha(db.read_bytes())==src.with_suffix('.db.sha').read_text().split()[0]
    ref=json.loads((out/('reference-'+p+'.json')).read_bytes())
    units={r['entryId']:r for r in json.loads((src/'manifest.json').read_bytes())['results']}
    assert set(ref)==set(rows)=={k for k,v in units.items() if v['language']=='c'}
    audit={}
    for key,row in rows.items():
        record=units[key]
        file=src/record['output']
        assert record['exitCode']==0 and ref[key]['source']==sha(Path(row['file']).read_bytes())
        raw=file.read_bytes() if file.exists() else zstd.decompress(file.with_suffix('.json.zst').read_bytes())
        t=json.loads(raw)
        verify_input(t,record,row,db)
        fns,got,amb,excluded=local_usage(t,row['file'])
        expected=ref[key]['records']
        assert set(expected)==fns
        want=Counter((fn,*event) for fn,events in expected.items() for event in events if event[0]!='external')
        external=sum(e[0]=='external' for ev in expected.values() for e in ev)
        audit[key]=dict(file=ref[key]['file'],functions=len(fns),source=ref[key]['source'],compiler=ref[key]['digest'],
            raw=sha(raw),want=sum(want.values()),got=sum(got.values()),common=sum((got&want).values()),
            expectedHash=signature(want),resultHash=signature(got),parameters=sum(n for r,n in want.items() if r[1]=='parameter'),
            missing=sorted((want-got).items()),extra=sorted((got-want).items()),excluded=excluded,external=external,otherKinds=amb)
    write(out/(label+'-'+p+'.json'),audit)
    print(label,p,len(audit),{k:sum(x[k] for x in audit.values()) for k in ('want','got','common','external')},flush=True)

if __name__=='__main__':
    out.mkdir(exist_ok=True)
    mode,*projects=sys.argv[1:]
    for p in projects:
        if mode=='reference':probe(p)
        else:compare(mode,p)
