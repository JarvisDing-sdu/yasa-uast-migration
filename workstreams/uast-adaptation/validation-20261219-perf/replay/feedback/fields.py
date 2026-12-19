"""Check C member access spelling, operator, expansion site and declaration independently."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json,sys,os
from pathlib import Path
from events import D,sha,reference,verify_input,operations,pos,zstd,kind,name
from locals import data_for,write,signature
out=D/'fields'

def source(path):
    if not path:return ''
    return os.path.relpath(os.path.abspath(path),D) if str(path).startswith(str(D)+'/') else os.path.normpath(path)

def extract(item):
    key,row=item
    return key, reference(row,D/'clang-fields.so')

def probe(p, *, out=out, extract=extract):
    db,rows=data_for(p)
    with ThreadPoolExecutor(max_workers=3) as pool:
        data=dict(pool.map(extract,rows.items()))
    write(out/('reference-'+p+'.json'),data)
    print(p,len(data),sum(len(seq) for r in data.values() for seq in r['records'].values()),flush=True)


def expected(ref):
    result=Counter()
    outside=0
    for fn,events in ref['records'].items():
        for op,line,payload in events:
            if op=='external':
                outside+=1
                continue
            label,path,decl,begin=payload.split('|')
            result[fn,op,label,line,source(path),int(decl),int(begin)]+=1
    return result,outside

def spelling(ident):
    return ident.get('_meta',{}).get('clangFieldSpelling',name(ident)) or ''

def actual(t,src):
    references={}
    for decl in kind(t,'VariableDeclaration'):
        clang=decl.get('_meta',{}).get('clang',{})
        if clang.get('kind')!='FieldDecl' or not clang.get('id'):continue
        ident=decl['id']
        label=spelling(ident)
        file,line=pos(ident)
        record=(label,source(file),line or -1,pos(decl)[1] or -1)
        assert references.setdefault(clang['id'],record)==record
    fns=set()
    excluded=Counter()
    result=Counter()
    sites=Counter()
    provenance={}
    for fn in kind(t,'FunctionDefinition'):
        if not fn.get('body') or pos(fn)[0]!=src:continue
        owner=name(fn['id'])
        assert owner and owner not in fns
        fns.add(owner)
        for n in operations(fn['body'],excluded):
            if n['type']!='MemberAccess':continue
            meta=n.get('_meta',{})
            if meta.get('clang',{}).get('kind')!='MemberExpr':continue
            ident=n['property']
            label=spelling(ident)
            op='->' if meta.get('pointer') else '.'
            if pos(ident)[0]!=src:
                excluded['outside-primary']+=1
                continue
            key=ident.get('_meta',{}).get('clangDeclarationId')
            if key in references:
                decl,file,line,start=references[key]
                if decl!=label:excluded['different-name']+=1
            else:
                excluded['no-field-definition' if key else 'no-target']+=1
                decl,file,line,start='','',-1,-1
                info=ident.get('_meta',{}).get('clangExternalField')
                if info:
                    assert key and info['line']>0 and info['beginLine']>0
                    stamp=(label,source(info['sourcefile']),info['line'],info['beginLine'])
                    assert provenance.setdefault(key,stamp)==stamp
                    sites[owner,op,label,pos(ident)[1] or -1,*stamp[1:]]+=1
            result[owner,op,label,pos(ident)[1] or -1,file,line,start,decl]+=1
    return fns,result,excluded,sites

def project(c,n):
    result=Counter()
    for k,v in c.items():result[k[:n]]+=v
    return result

def review(ref,t,src):
    want,external=expected(ref)
    fns,seen,excluded,sites=actual(t,src)
    assert set(ref['records'])==fns
    got=project(seen,7)
    match=[sum((project(got,n)&project(want,n)).values()) for n in (3,4,5,6,7)]
    mistakes=[(k,v) for k,v in seen.items() if k[2]!=k[-1]]
    unresolved=want-got
    return dict(functions=len(fns),want=sum(want.values()),got=sum(got.values()),match=match,
                headerSites=sum(sites.values()),headerVerified=sum((unresolved&sites).values()),
                wrongSite=sorted((sites-unresolved).items()),withoutSite=sorted((unresolved-sites).items()),
                siteHash=signature(sites),
                missing=sorted((want-got).items()),extra=sorted((got-want).items()),
                external=external,excluded=excluded,differentNames=mistakes,
                anonymous=sum(v for k,v in want.items() if not k[2]),
                expectedHash=signature(want),resultHash=signature(got))

def compare(label,p, *, out=out, review=review, stats=('want','got','external','anonymous')):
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
        audit[key]=dict(file=ref[key]['file'],source=ref[key]['source'],compiler=ref[key]['digest'],
            raw=sha(raw),**review(ref[key],t,row['file']))
    write(out/(label+'-'+p+'.json'),audit)
    print(label,p,len(audit),{k:sum(x[k] for x in audit.values()) for k in stats},
          [sum(r) for r in zip(*(a['match'] for a in audit.values()))],flush=True)

if __name__=='__main__':
    out.mkdir(exist_ok=True)
    mode,*projects=sys.argv[1:]
    for p in projects:
        if mode=='reference':probe(p)
        else:compare(mode,p)
