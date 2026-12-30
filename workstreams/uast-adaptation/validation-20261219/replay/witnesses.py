"""Rebuilt from the recorded source expectations and first-run script excerpts.

The original temporary verifier did not survive the interruption. These checks
reproduce the intended contracts for ten functions, without claiming that this
file has the original verifier's digest. Run them on both types of export.
"""

from look import D, pos, walk

if not __debug__:
    raise RuntimeError("Run without -O so structural assertions stay active")


tests = {
    'recast': ('Recast/Source/Recast.cpp', ['rcSqrt']),
    'zxing': ('core/src/BitArray.cpp', ['bitwiseXOR', 'toBytes']),
    'geographic': ('src/Geodesic.cpp', ['DirectLine', 'ArcDirectLine']),
    'haru': ('src/hpdf_page_operator.c', ['HPDF_Page_SetLineWidth']),
    'xlsx': ('src/format.c', ['format_set_font_size', 'format_set_font_color']),
    'taglib': ('taglib/tag.cpp', ['isEmpty']),
    'bullet': ('src/BulletCollision/BroadphaseCollision/btSimpleBroadphase.cpp', ['testAabbOverlap']),
}


def kind(tree, expected):
    return [node for node in walk(tree) if node['type'] == expected]


def name(node):
    return node.get('name') or node.get('property', {}).get('name')


def calls(tree, callee):
    return [c for c in kind(tree, 'CallExpression') if name(c['callee']) == callee]


def ident(node):
    assert node['type'] == 'Identifier', node['type']
    return node['name']


def returned(body, constructor=None):
    ret, = kind(body, 'ReturnStatement')
    expr = ret['argument']
    # Clang can explicitly represent the copy/move to the return object.
    if constructor and expr['type'] == 'NewExpression':
        assert ident(expr['callee']) == constructor
        expr, = expr['arguments']
    return expr


def indexed(expr):
    assert expr['type'] == 'CallExpression' and name(expr['callee']) == 'operator[]'
    index, = expr['arguments']
    assert ident(index) == 'i'
    return expr['callee']['object']


def unwrap_cast(expr):
    while expr['type'] == 'CastExpression':
        expr = expr['expression']
    return expr


def conjuncts(expr):
    if expr.get('operator') == '&&':
        return conjuncts(expr['left']) + conjuncts(expr['right'])
    return [expr]


def check(tree, project):
    """Check only the selected definitions from the intended source file."""
    file, functions = tests[project]
    found = []
    for function in functions:
        body, = [node['body'] for node in kind(tree, 'FunctionDefinition')
                 if (node.get('id') or {}).get('name') == function and pos(node)[0] == str(D / project / file)]
        if project == 'recast':
            root, = kind(body, 'CallExpression')
            assert root is returned(body) and ident(root['callee']) == 'sqrtf'
            assert list(map(ident, root['arguments'])) == ['x']
        elif function == 'bitwiseXOR':
            write, = kind(body, 'AssignmentExpression')
            assert write['operator'] == '^='
            left, right = indexed(write['left']), indexed(write['right'])
            assert name(left) == name(right) == '_bits'
            assert left['object']['type'] == 'ThisExpression' and ident(right['object']) == 'other'
            assert all(write[s]['_meta']['clangIndexedReference'] == '<std::vector.elements>'
                       for s in ('left', 'right'))
        elif function == 'toBytes':
            append, = calls(body, 'AppendBit')
            dest, bit = append['arguments']
            assert ident(indexed(dest)) == 'res'
            branch = unwrap_cast(bit)
            assert branch['type'] == 'ConditionalExpression'
            get, = calls(body, 'get')
            assert get is unwrap_cast(branch['consequent']) and branch['alternative']['value'] == 0
            increment, = get['arguments']
            assert increment['type'] == 'UnaryExpression' and increment['isSuffix'] and increment['operator'] == '++'
            assert ident(increment['argument']) == 'bitOffset'
            assert [u for u in kind(body, 'UnaryExpression')
                    if u['operator'] == '++' and name(u['argument']) == 'bitOffset'] == [increment]
            assert ident(returned(body, 'ByteArray')) == 'res'
        elif project == 'geographic':
            target, = calls(body, 'GenDirectLine')
            assert target is returned(body, 'GeodesicLine')
            latitude, longitude, azimuth, flag, distance, caps = target['arguments']
            arc = function == 'ArcDirectLine'
            assert flag['type'] == 'Literal' and flag['value'] is arc
            assert list(map(ident, [latitude, longitude, azimuth, distance, caps])) == [
                'lat1', 'lon1', 'azi1', 'a12' if arc else 's12', 'caps']
        elif project == 'bullet':
            initializers = [v for v in kind(body, 'VariableDeclaration') if name(v['id']) in ('p0', 'p1')]
            assert [name(v['id']) for v in initializers] == ['p0', 'p1']
            for i, v in enumerate(initializers):
                init, = calls(v['init'], 'getSimpleProxyFromProxy')
                assert [ident(a) for a in init['arguments']] == ['proxy' + str(i)]
            overlap, = calls(body, 'aabbOverlap')
            assert overlap is returned(body) and list(map(ident, overlap['arguments'])) == ['p0', 'p1']
        elif project == 'xlsx':
            field = function.removeprefix('format_set_')
            param = field.removeprefix('font_')
            write, = kind(body, 'AssignmentExpression')
            assert ident(write['left']['object']) == 'self' and name(write['left']) == field
            assert write['operator'] == '=' and ident(write['right']) == param
            if param == 'size':
                guard, = kind(body, 'IfStatement')
                assert write in kind(guard['consequent'], 'AssignmentExpression')
                lower, upper = conjuncts(guard['test'])
                assert [lower['operator'], upper['operator']] == ['>=', '<=']
                assert ident(lower['left']) == ident(upper['left']) == 'size'
        elif project == 'taglib':
            terms = conjuncts(returned(body))
            assert len(terms) == 7
            for term, which in zip(terms[:5], ['title', 'artist', 'album', 'comment', 'genre']):
                outer, = calls(term, 'isEmpty')
                inner, = calls(term, which)
                assert outer is term and outer['callee']['object'] is inner
                assert not outer['arguments'] and not inner['arguments']
            for term, which in zip(terms[5:], ['year', 'track']):
                assert term['operator'] == '==' and term['right']['value'] == 0
                value, = calls(term, which)
                assert unwrap_cast(term['left']) is value and not value['arguments']
        elif project == 'haru':
            real, = calls(body, 'HPDF_Stream_WriteReal')
            string, = calls(body, 'HPDF_Stream_WriteStr')
            stream, width = real['arguments']
            assert name(stream) == 'stream' and ident(stream['object']) == 'attr'
            assert ident(width) == 'line_width'
            write, = [a for a in kind(body, 'AssignmentExpression') if name(a['left']) == 'line_width']
            assert write['operator'] == '=' and ident(write['right']) == 'line_width'
            state = write['left']['object']
            assert name(state) == 'gstate' and ident(state['object']) == 'attr'
            last = kind(body, 'ReturnStatement')[-1]
            assert ident(last['argument']) == 'ret'
            order = [id(n) for n in walk(body)]
            assert order.index(id(real)) < order.index(id(string)) < order.index(id(write)) < order.index(id(last))
        else:
            raise AssertionError(f'No structural contract for {project}/{function}')
        found.append(function)
    return found
