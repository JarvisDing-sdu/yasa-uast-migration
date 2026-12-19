"""Check both official commands, including repeated file paths with different options."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import os
import shlex
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "validation-20261219/replay"))
from look import D, pos, trees, walk
from witnesses import ident, kind, name, returned, unwrap_cast
from verify import digest, verify_input

ROOT = Path(os.environ['ROOT']).resolve()
if not __debug__:
    raise RuntimeError("Run without Python optimization")

def op(node, symbol):
    assert node['operator'] == symbol and node['type'] in ('BinaryExpression', 'AssignmentExpression')
    return node['left'], node['right']

def member(node, field):
    assert node['type'] == 'MemberAccess' and not node['computed']
    assert ident(node['property']) == field
    return node['object']

def call(expr, target):
    assert expr['type'] == 'CallExpression' and name(expr['callee']) == target
    return expr['arguments']

def fun(tree, path, fn, line=None):
    node, = [n for n in kind(tree, 'FunctionDefinition') if name(n.get('id') or {}) == fn
             and pos(n)[0] == str(path) and (line is None or pos(n)[1] == line)]
    return node['body']

def webp(tree, path):
    guard, tail = fun(tree, path, 'WebPPictureAlloc')['body']
    release, = fun(tree, path, 'WebPPictureFree')['body']
    for node in (guard, release):
        assert node['type'] == 'IfStatement' and not node.get('alternative')
        obj, zero = op(node['test'], '!=')
        assert ident(obj) == 'picture' and unwrap_cast(zero)['value'] == 0
    assert tail['type'] == 'ReturnStatement' and tail['argument']['value'] == 1
    free, branch = guard['consequent']['body']
    arg, = call(free['expression'], 'WebPPictureFree')
    assert ident(arg) == 'picture' and branch['type'] == 'IfStatement'
    expr = branch['test']
    assert expr['type'] == 'UnaryExpression' and expr['operator'] == '!'
    assert ident(member(expr['argument'], 'use_argb')) == 'picture'
    for key, mode in (('consequent', 'YUVA'), ('alternative', 'ARGB')):
        arg, = call(returned(branch[key]), 'WebPPictureAlloc' + mode)
        assert ident(arg) == 'picture'
    yuv, argb, reset = release['consequent']['body']
    for node, field in ((yuv, 'memory_'), (argb, 'memory_argb_')):
        arg, = call(node['expression'], 'WebPSafeFree')
        assert ident(member(arg, field)) == 'picture'
    arg, = call(reset['expression'], 'WebPPictureResetBuffers')
    assert ident(arg) == 'picture'
    return ['WebPPictureAlloc', 'WebPPictureFree']

def spatial(tree, path):
    def coord(node, variable):
        assert node['type'] == 'MemberAccess' and node['computed'] and ident(node['property']) == variable
        return member(node['object'], 'm_pCoords')
    guard, ret = fun(tree, path, 'getCoordinate')['body']
    index, end = op(guard['test'], '>=')
    assert ident(index) == 'index' and member(end, 'm_dimension')['type'] == 'ThisExpression'
    throw = guard['consequent']
    assert throw['type'] == 'ThrowStatement' and name(throw['argument']['callee']) == 'Tools::IndexOutOfBoundsException'
    assert any(name(n) == 'index' for n in kind(throw, 'Identifier'))
    assert coord(returned(ret), 'index')['type'] == 'ThisExpression'
    _, init, loop, last = fun(tree, path, 'getMinimumDistance', 214)['body']
    assert ident(init['id']) == 'ret' and init['init']['value'] == 0
    assert loop['type'] == 'ForStatement'
    var, bound = op(loop['test'], '<')
    assert ident(var) == 'cDim' and member(bound, 'm_dimension')['type'] == 'ThisExpression'
    statement, = loop['body']['body']
    acc, pow_call = op(statement['expression'], '+=')
    delta, degree = call(pow_call, 'pow')
    lhs, rhs = op(delta, '-')
    assert ident(acc) == 'ret' and degree['value'] == 2
    assert coord(lhs, 'cDim')['type'] == 'ThisExpression' and ident(coord(rhs, 'cDim')) == 'p'
    result, = call(returned(last), 'sqrt')
    assert ident(result) == 'ret'
    return ['getCoordinate', 'getMinimumDistance(Point)']

def flatbuffers(tree, path):
    for fn in ('StripExtension', 'GetExtension'):
        start, tail = fun(tree, path, fn)['body']
        assert ident(start['id']) == 'i'
        dot, limit = call(start['init'], 'find_last_of')
        assert ident(member(start['init']['callee'], 'find_last_of')) == 'filepath' and dot['value'] == ord('.')
        choice = returned(tail)
        assert choice['type'] == 'ConditionalExpression'
        idx, npos = op(choice['test'], '!=')
        assert ident(idx) == 'i'
        fragment, other = choice['consequent'], choice['alternative']
        offset, length = call(fragment, 'substr')
        assert ident(member(fragment['callee'], 'substr')) == 'filepath' and other['type'] == 'NewExpression'
        defaults = [limit]
        if fn == 'StripExtension':
            assert offset['value'] == 0 and ident(length) == 'i' and ident(other['arguments'][0]) == 'filepath'
        else:
            index, one = op(offset, '+')
            assert ident(index) == 'i' and one['value'] == 1 and other['arguments'][0]['value'] == ''
            defaults.append(length)
        for actual in defaults:
            assert ident(actual) == ident(npos) == 'npos'
            assert actual['_meta']['clangDeclarationId'] == npos['_meta']['clangDeclarationId']
            assert pos(actual)[0] != str(path) and pos(actual)[1] > 0
    return ['StripExtension', 'GetExtension']

CASES = {
    'webp': ('src/enc/picture_enc.c', webp),
    'spatial': ('src/spatialindex/Point.cc', spatial),
    'flatbuffers': ('src/util.cpp', flatbuffers),
}

def entry_id(record):
    argv = record['arguments'] if 'arguments' in record else shlex.split(record['command'])
    raw = json.dumps([record['directory'], record['file'], argv], ensure_ascii=False, separators=(',', ':'))
    return hashlib.sha256(raw.encode()).hexdigest()

def verify(run, project):
    engine = ROOT / 'engine'
    source, contract = CASES[project]
    target = D / project / source
    folder = D / run / project
    db = D / (project + '-build/compile_commands.json')
    records = json.loads(db.read_text())
    entries = {entry_id(r):r for r in records}
    manifest = json.loads((folder / 'manifest.json').read_text())
    rows = manifest['results']
    assert len(records) == len(entries) == len(rows) == manifest['total'] == manifest['completed']
    assert set(entries) == {r['entryId'] for r in rows} and len(rows) == len({r['output'] for r in rows})
    assert digest(db) == folder.with_suffix('.db.sha').read_text().split()[0]
    for line in (folder.parent / 'mapper.sha').read_text().splitlines():
        sha, file = line.split()
        assert digest(engine / file) == sha
    unique = Counter(r['file'] for r in records)
    assert all(r['output'] and r['exitCode'] == r['diagnostics'] == 0 and r['frontend']['actual'] == 'native' for r in rows)
    if project == 'spatial':
        assert Counter(unique.values()) == {1:30, 2:11}
    verified, witnesses, both, counts, flag_sets = 0, [], [], Counter(), []
    if folder.with_suffix('.packed.json').exists():
        from stream import single_trees
        exports = single_trees(folder)
    else:
        exports = trees(run, project)
    for row, tree in exports:
        record = entries[row['entryId']]
        assert row['sourceFile'] == record['file']
        verify_input(tree, row, record, db)
        verified += 1
        counts.update(n['type'] for n in walk(tree))
        path = Path(record['file'])
        probe = path == target
        double = project == 'spatial' and path.name == 'BoundsQuery.cc'
        if probe or double:
            single = folder.with_suffix('.' + row['entryId'] + '.probe.json')
            if not single.exists():
                cmd = ['node', '--import', 'tsx', 'src/main.ts', '--language', 'c-cpp', '--dumpAST',
                       '--sourcePath', str(path), '--compileCommands', str(db), '--report', str(single)]
                if unique[str(path)] > 1:
                    cmd += ['--cCompileEntry', row['entryId']]
                subprocess.run(cmd, cwd=engine, check=True)
            doc = json.loads(single.read_text())
            verify_input(doc, row, record, db)
            if probe:
                witnesses = contract(tree, path)
                assert witnesses == contract(doc, path)
            if double:
                flags = [a for a in doc['_meta']['compilerDump']['argv'] if a.startswith('-DHAVE_')]
                flag_sets.append(flags)
            both.append(dict(file=path.name, entry=row['entryId'], single_sha256=digest(single)))
        del tree
    assert verified == len(records) and witnesses
    if project == 'spatial':
        assert sorted(map(len, flag_sets)) == [0,5]
    audit = dict(inputs_verified=verified, files=len(unique), assertions=witnesses,
                 single_and_bulk=both, repeated_file_flags=flag_sets, counts=counts)
    folder.with_suffix('.audit.json').write_text(json.dumps(audit, ensure_ascii=False))
    print(run, project, len(unique), verified, witnesses, len(both), flush=True)

if __name__ == '__main__':
    if set(sys.argv[2:]) & {'opus','benchmark','poco'}:
        from holdout import HELD
        CASES.update(HELD)
    if set(sys.argv[2:]) & {'yaml','abseil','draco','zstd'}:
        from feedback.fresh import FRESH
        CASES.update(FRESH)
    if set(sys.argv[2:]) & {'libzip','brotli','libzmq','ebml','glslang'}:
        from feedback.independent import INDEPENDENT
        CASES.update(INDEPENDENT)
    if set(sys.argv[2:]) & {'imath','capnp','zng','geos'}:
        from feedback.further import FURTHER
        CASES.update(FURTHER)
    for p in sys.argv[2:]:
        verify(sys.argv[1], p)
