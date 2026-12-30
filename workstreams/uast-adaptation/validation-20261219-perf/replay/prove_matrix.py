"""Audit a verified reference return. Keep every other node, ID relationship and diagnostic."""
from check_projects import *
import re

def check_grid(tree, fixed):
    path = D / 'bullet/src/BulletCollision/CollisionShapes/btMiniSDF.cpp'
    lines = path.read_text().splitlines()
    actual = []
    for n in kind(tree, 'AssignmentExpression'):
        left = n['left']
        if left.get('type') != 'CallExpression' or name(left['callee']) != 'operator()':
            continue
        file, loc = pos(left)
        assert file == str(path) and ident(member(left['callee'], 'operator()')) == 'dN'
        proof = left['_meta'].get('clangIndexedPath')
        assert proof == (['m_vec', 0, 'm_floats', 1] if fixed else None)
        i,j = [x['value'] for x in left['arguments']]
        assert re.match(r'^\s*dN\(%d,\s*%d\)\s*=' % (i,j),lines[loc-1])
        actual.append([loc, i, j])
    assert [a[1:] for a in actual] == [[i,j] for i in range(32) for j in range(3)]
    assert tree['_meta']['clangBackend']['unsupported'].get('assignment_location_semantics',0) == (0 if fixed else 96)
    return actual

def normalized(raw):
    ids = {}
    def rename(m):
        key = m[2]
        if key == b'0x0':
            return m[0]
        return b'"' + m[1] + b'":"@' + str(ids.setdefault(key,len(ids)+1)).encode() + b'"'
    raw = re.sub(rb'"(id|clangDeclarationId|declarationId|declaration|selected|declared|specializationDeclId|clangAutomaticDestructor|inheritedFrom)":"(0x[\da-f]+)"',rename,raw)
    return re.sub(rb'"(nativeAttemptMs|fallbackMs|totalMs)":\d+',rb'"\1":0',raw)

if __name__ == '__main__':
    run = 'matrix'
    before, after = [json.loads((D/c/'bullet.hashes.json').read_bytes()) for c in ('before',run)]
    assert set(before) == set(after) and len(before) == 97
    entry, = [e for e in before if before[e]['sha256'] != after[e]['sha256']]
    paths = [D/c/'bullet'/(entry+'.json') for c in ('before',run)]
    source, improved = [p.read_bytes() for p in paths]
    probes = [check_grid(json.loads(x), flag) for x,flag in ((source,False),(improved,True))]
    row, = [r for r in json.loads((D/run/'bullet/manifest.json').read_bytes())['results'] if r['entryId']==entry]
    db = D / 'bullet-build/compile_commands.json'
    record, = [r for r in json.loads(db.read_bytes()) if entry_id(r)==entry]
    oracle = D/'work/bullet-first.json'
    if not oracle.exists():
        oracle.parent.mkdir(exist_ok=True)
        subprocess.run(['node','--import','tsx','src/main.ts','--language','c-cpp','--sourcePath',record['file'],
                        '--compileCommands',str(db),'--dumpAST','--report',str(oracle)],cwd=ROOT/'engine',check=True)
    single = json.loads(oracle.read_bytes())
    verify_input(single,row,record,db)
    assert probes[0] == probes[1] == check_grid(single,True)
    path = b',"clangIndexedPath":["m_vec",0,"m_floats",1]'
    lost = b',"assignment_location_semantics":96'
    assert improved.count(path)==96 and source.count(lost)==1
    body = normalized(improved.replace(path,b''))
    assert body == normalized(source.replace(lost,b''))
    result = dict(before='before',after=run,unit=entry,unchanged=96,changed=1,
                  whole_tree_except_addresses_and_diagnostic=hashlib.sha256(body).hexdigest(),
                  single_sha256=digest(oracle),cells=probes[0])
    (D/run/'bullet.grid.json').write_text(json.dumps(result))
    print('Verified 96 writes across 32 rows, 3 columns. Only path metadata and one diagnostic count changed.')
