"""Verify original and recovered C++ write sites, including the actual selected overload."""
from collections import Counter
from compression import zstd
from hashlib import sha256
import json, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from check_projects import D, ROOT, entry_id, kind, pos, name, verify_input

if not __debug__:
    raise RuntimeError("Enable assertions")

base = D/'poco/Foundation/src'
db = D/'poco-build/compile_commands.json'
record, = [r for r in json.loads(db.read_bytes()) if r['file'] == str(base/'NumericString.cpp')]
entry = entry_id(record)
raw = [59,68,78,143,150,191,196,203,226,231,267,272,298,304,379,395,413,542,737,740,757,761,781,790]
indices = {'utils.h':[322,352], 'double-to-string.cc':[406,412,413,444],
           'bignum-dtoa.cc':[120,168,201,293,304,309,314,351],
           'fast-dtoa.cc':[209,217,351,387,462,496,660],
           'fixed-dtoa.cc':[123,136,144,145,192,204,213,257,280,302,387,396]}
expected = Counter([('RawBigit','bignum.cc',n) for n in raw] +
                   [('operator[]',p,n) for p,ns in indices.items() for n in ns])


def check(tree, fixed):
    diag = tree['_meta']['clangBackend']['unsupported']
    verify_input(tree,dict(entryId=entry,language='cpp',conversionDiagnostics=diag), record, db)
    assert diag.get('assignment_location_semantics',0) == (0 if fixed else 57)
    methods = {fn['_meta']['clang']['id']:fn for fn in kind(tree,'FunctionDefinition')
               if fn.get('id',{}).get('name') in ('RawBigit','operator[]')}
    calls = [(str(Path(pos(n)[0]).name),pos(n)[1],n['_meta'].get('clang',{}).get('kind'),
              n['_meta'].get('clangSameUnitMethod'),len(n['arguments'])) for n in kind(tree,'CallExpression')]
    linked = []
    for node in kind(tree,'AssignmentExpression'):
        lhs = node['left']
        if lhs['type']!='CallExpression' or lhs['_meta'].get('clangStdSubscript'):
            continue
        f, line = pos(lhs)
        f = str(Path(f).relative_to(base))
        m = lhs['_meta']
        method = name(lhs['callee'])
        assert (method,f,line) in expected
        target = methods[lhs['callee']['property']['_meta']['clangDeclarationId']]
        assert target['_meta']['clang']['mangledName']==m['clangSameUnitMethod']
        assert len(lhs['arguments'])==1
        if method=='RawBigit':
            assert pos(target)==(str(base/'bignum.cc'),36)
            assert m.get('clangStoragePath')==(['bigits_buffer_',0] if fixed else None)
        else:
            assert pos(target)==(str(base/'utils.h'),275)
            assert m.get('clangIndexedReference')==('start_' if fixed else None)
        linked.append((method,f,line))
    assert Counter(linked)==expected and len(calls)==1390
    return dict(call_list=sha256(json.dumps(calls).encode()).hexdigest(),calls=len(calls),writes=len(linked),
                diagnostics=diag,methods=Counter(e[0] for e in linked))


def batch(label):
    path = D/label/'poco'/(entry+'.json.zst')
    return json.loads(zstd.decompress(path.read_bytes()))


def main(label):
    assert 'return bigits_buffer_[index];' in (base/'bignum.cc').read_text().splitlines()[37]
    assert 'return start_[index];' in (base/'utils.h').read_text().splitlines()[276]
    file = D/'next'/('array-'+label+'-raw.json')
    subprocess.run(['node','--import','tsx','src/main.ts','--language','c-cpp','--dumpAST',
        '--sourcePath',record['file'],'--compileCommands',str(db),'--report',str(file)],cwd=ROOT/'engine',check=True)
    old = check(batch('latest'),False)
    single = check(json.loads(file.read_bytes()),True)
    current = check(batch(label),True)
    assert current==single and current['call_list']==old['call_list']
    assert (Counter(old['diagnostics'])-Counter(current['diagnostics']))=={'assignment_location_semantics':57}
    assert not (Counter(current['diagnostics'])-Counter(old['diagnostics']))
    data = dict(label=label,entry=entry,before=old,single=single,batch=current,lines={'bignum.cc':raw,**indices})
    (D/'next'/('array-'+label+'-checked.json')).write_text(json.dumps(data,indent=2)+'\n')
    print(label,entry[:10],current['methods'],current['calls'],'calls retained, single and batch agree')


if __name__=='__main__':
    main(sys.argv[1])
