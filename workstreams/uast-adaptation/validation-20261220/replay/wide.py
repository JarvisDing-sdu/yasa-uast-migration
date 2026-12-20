"""Check large JSON files without materializing them as one JavaScript string."""
from pathlib import Path
from collections import Counter
from compression import zstd
from hashlib import sha256
import json, re, sys
from freeze import D

# Same renaming as validation-20261219-perf/replay/fingerprint.cjs. Hash
# successive slices to avoid constructing another full copy of the dump.
atom = re.compile(rb'"(id|clangDeclarationId|declarationId|declaration|selected|declared|specializationDeclId|clangAutomaticDestructor|inheritedFrom)":"(0x[0-9a-f]+)"|"(nativeAttemptMs|fallbackMs|totalMs)":\d+')

def fingerprint(data):
    table, result, end = {}, sha256(), 0
    view = memoryview(data)
    for m in atom.finditer(data):
        field, key, timing = m.groups()
        if key == b'0x0':
            continue
        result.update(view[end:m.start()])
        result.update(b'"'+timing+b'":0' if timing else
                      b'"'+field+b'":"@'+str(table.setdefault(key,len(table)+1)).encode()+b'"')
        end=m.end()
    result.update(view[end:])
    return dict(sha256=result.hexdigest(),ids=len(table),bytes=len(data))

def packed(file):
    if file.name.endswith('.zst'):
        return zstd.decompress(file.read_bytes())
    return file.read_bytes()

# Compress only the temporary in-memory representation of fully parsed
# integer properties. Check every numeric element and its index in source
# order. The export and the full-tree fingerprint use the untouched bytes.
def reduce_property(d):
    if d.get('type') == 'ObjectProperty':
        k, v = d.get('key'), d.get('value')
        if (isinstance(k,dict) and isinstance(v,dict) and k.get('type')==v.get('type')=='Literal'
            and type(k.get('value')) is int and type(v.get('value')) is int):
            return (k['value'],v['value'])
    return d

def verify_tables(tree):
    header = D/'exr/src/lib/OpenEXR/dwaLookups.h'
    source = header.read_text()
    results={}
    for name, init in re.findall(r'static const unsigned (?:short|int) (\w+)\[\] = \{([^}]+)\}',source):
        expected=[int(x.strip(),0) for x in init.split(',') if x.strip()]
        decl, = [n for n in tree['body'] if n.get('type')=='VariableDeclaration' and
                 n['id'].get('name')==name and n['id']['_meta']['originalLocation']['physicalFile']==str(header)]
        assert decl['init']['_meta']['isArray']
        actual = decl['init']['properties']
        assert len(actual)==len(expected)
        assert all(item==(i,value) for i,(item,value) in enumerate(zip(actual,expected,strict=True))), name
        results[name]=dict(length=len(expected),sha256=sha256(json.dumps(expected,separators=(',',':')).encode()).hexdigest())
    assert len(results)==5 and sum(x['length'] for x in results.values())==786432
    return dict(header=sha256(header.read_bytes()).hexdigest(),tables=results)

def parse(data):
    return json.loads(data,object_hook=reduce_property) if len(data)>256*1024**2 else json.loads(data)

if __name__=='__main__':
    for file in sys.argv[1:]:
        data=packed(Path(file))
        summary=fingerprint(data)
        root=parse(data)
        print(json.dumps(dict(normalized=summary,backend=root['_meta']['compilerDump']['frontend'],
             arrays=verify_tables(root),syntax=root['_meta']['parseErrors'],
             gaps=root['_meta']['clangBackend']['unsupported']),indent=2))
