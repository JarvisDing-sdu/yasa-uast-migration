"""Diagnose the R10 shape regression. Preserve the old table contract for the final run."""
import argparse
import json
from pathlib import Path
import re
from compression import zstd
from readback import digest, obj, save, sha

def inspect(work, run):
    header=work/'exr/src/lib/OpenEXR/dwaLookups.h'
    inputs={name:[int(x.strip(),0) for x in init.split(',') if x.strip()] for name,init in
            re.findall(r'static const unsigned (?:short|int) (\w+)\[\] = \{([^}]+)\}',header.read_text())}
    assert len(inputs)==5 and sum(map(len,inputs.values()))==786432
    items=[]
    dir=work/run
    rows=obj(dir/'exr/manifest.json')['results']
    for row in rows:
        name=Path(row['sourceFile']).name
        if name not in ('internal_dwa.c','ImfDwaCompressor.cpp'):continue
        key=row['entryId']
        meta=obj(dir/'exr.packed.json')[key]
        raw=zstd.decompress((dir/'exr'/(key+'.json.zst')).read_bytes())
        assert len(raw)==meta['bytes'] and sha(raw)==meta['sha256']
        def decode(node):
            if node.get('type')=='ObjectProperty':
                k,v=node['key'],node['value']
                if isinstance(k,dict) and k.get('type')=='Literal' and type(k['value']) is int and isinstance(v,dict):
                    cast=v.get('_meta',{}).get('clangIntegerCast')
                    if (v.get('type')=='CastExpression' and v['_meta']['clang']['kind']=='ImplicitCastExpr' and
                        v['_meta']['clang']['type'] in ('unsigned short','const unsigned short') and
                        cast=={'bits':16,'unsigned':True} and
                        v['expression'].get('type')=='Literal' and type(v['expression']['value']) is int and
                        0<=v['expression']['value']<=65535):
                        return (k['value'],v['expression']['value'],True)
                    if v.get('type')=='Literal' and type(v['value']) is int:
                        return (k['value'],v['value'],False)
            return node
        tree=json.loads(raw,object_hook=decode)
        result={}
        for table,values in inputs.items():
            var,=[v for v in tree['body'] if v.get('type')=='VariableDeclaration' and
                    v['id'].get('name')==table and v['id']['_meta']['originalLocation']['physicalFile']==str(header)]
            props=var['init']['properties']
            assert var['init']['_meta']['isArray'] and len(props)==len(values)
            for i,(prop,expected) in enumerate(zip(props,values,strict=True)):
                assert isinstance(prop,tuple) and prop[:2]==(i,expected),(table,i,str(prop)[:300])
            result[table]=dict(length=len(values),wrappers=sum(v[2] for v in props),
                               sha256=sha(json.dumps(values,separators=(',',':')).encode()))
        item=dict(file=name,entry=key,header=digest(header),tables=result,bytes=len(raw),hash=meta['sha256'])
        items.append(item)
        print(name,len(raw),'bytes',sum(t['wrappers'] for t in result.values()),'redundant implicit conversions',flush=True)
        del raw,tree,props,var
    assert len(items)==2
    return items

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('run')
    p.add_argument('result',type=Path)
    a=p.parse_args()
    save(a.result,inspect(a.work.resolve(),a.run))
