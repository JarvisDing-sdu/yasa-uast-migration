"""Source contracts fixed in fresh.md before the first four-project dump."""
from check_projects import fun, ident, pos, kind, member, op, call, returned, unwrap_cast, name
from holdout import expr, branch, writes_then_return


def field(lhs, prop):
    assert member(lhs, prop)['type'] == 'ThisExpression'


def write(stmt, prop):
    assert stmt['type'] == 'ExpressionStatement'
    lhs, rhs = op(stmt['expression'], '=')
    field(lhs, prop)
    return unwrap_cast(rhs)


def yaml(tree, path):
    for fn, line, enum in [('set_null',78,1), ('set_scalar',83,2)]:
        flag, ty, *extra = fun(tree,path,fn,line)['body']
        assert write(flag,'m_isDefined')['value'] is True
        assert write(ty,'m_type')['value'] == enum
        if fn == 'set_scalar':
            stmt, = extra
            c = stmt['expression']
            args = call(c,'operator=')
            if c['callee']['type'] == 'MemberAccess':
                receiver = c['callee']['object']
            else:
                receiver, *args = args
            field(receiver,'m_scalar')
            source, = args
            assert ident(source) == 'scalar'
        else:
            assert not extra
    return ['set_null', 'set_scalar']


def target(tree, callee):
    decl = callee['property'] if callee['type'] == 'MemberAccess' else callee
    ref = decl['_meta']['clangDeclarationId']
    candidates = [n for n in kind(tree,'FunctionDefinition')
                  if n.get('_meta',{}).get('clang',{}).get('id') == ref]
    definition, = candidates
    return definition


def abseil(tree, path):
    refs = set()
    for fn, line, boolean in [('AsciiStrToLower',220,0), ('AsciiStrToUpper',225,1)]:
        c = returned(fun(tree,path,fn,line))
        args = call(c,'AsciiStrCaseFold')
        assert list(map(ident,args)) == ['dst','src','n']
        definition = target(tree,c['callee'])
        assert ident(definition['id']) == 'AsciiStrCaseFold'
        assert pos(definition)[0] == str(path)
        info = definition['_meta']['clang']
        # The Itanium C++ ABI in this build encodes bool constants as Lb0E / Lb1E.
        assert 'AsciiStrCaseFoldILb%dE' % boolean in info['mangledName']
        refs.add(info['id'])
    assert len(refs) == 2
    return ['AsciiStrToLower(dst,src,n)', 'AsciiStrToUpper(dst,src,n)']


def draco(tree, path):
    c, = fun(tree,path,'Init',29)['body']
    c = c['expression']
    data, size, ver = call(c,'Init')
    field(c['callee'],'Init')
    assert (ident(data),ident(size)) == ('data','data_size')
    field(ver,'bitstream_version_')
    # The call refers to the earlier declaration in the header. Clang uses
    # different IDs for that declaration and the out-of-line definition.
    ref = c['callee']['property']['_meta']['clangDeclarationId']
    declaration, = [n for n in kind(tree,'Noop')
                    if n.get('_meta',{}).get('clang',{}).get('id')==ref]
    assert pos(declaration)==(str(path.with_suffix('.h')),43)
    symbol=declaration['_meta']['clang']['mangledName']
    assert symbol and c['_meta']['clangSameUnitMethod']==symbol==c['callee']['_meta']['clangDirectMethod']
    definition, = [n for n in kind(tree,'FunctionDefinition')
                   if n.get('_meta',{}).get('clangDirectMethodDefinition')==symbol]
    assert pos(definition)==(str(path),33) and ident(definition['id'])=='Init'
    assert definition['_meta']['clang']['mangledName']==definition['_meta']['clangSameUnitMethodDefinition']==symbol
    assert definition['_meta']['clang']['type']==declaration['_meta']['clang']['type']
    rows = fun(tree,path,'Init',33)['body']
    assert len(rows)==4
    for stmt, prop, var in zip(rows,['data_','data_size_','bitstream_version_','pos_'],
                              ['data','data_size','version',None]):
        val=write(stmt,prop)
        if var:
            assert ident(val)==var
        else:
            assert val['type']=='Literal' and val['value']==0
    return ['Init(data,size)','Init(data,size,version)']


def postfix(node):
    assert node['type']=='UnaryExpression' and node['operator']=='++' and node['isSuffix']
    return node['argument']


def zstd(tree, path):
    body = fun(tree,path,'HIST_count_simple',39)
    early, = [s for s in body['body'] if s['type']=='IfStatement']
    then,alt = branch(early,('==','srcSize',0))
    assert alt is None
    writes_then_return(then,[('=',('*','maxSymbolValuePtr'),0)],0)
    loop, _ = kind(body,'WhileStatement')
    assert expr(loop['test']) == ('<','ip','end')
    updates = [n for n in kind(loop,'UnaryExpression') if n.get('operator')=='++']
    assert len(updates)==2
    cell = postfix(updates[0])
    assert cell['type']=='MemberAccess' and cell['computed'] and ident(cell['object'])=='count'
    idx=cell['property']
    assert idx['type']=='DereferenceExpression' and ident(postfix(idx['argument']))=='ip'
    assert any(expr(s)==('=',('*','maxSymbolValuePtr'),'maxSymbolValue')
               for s in kind(body,'AssignmentExpression') if s['left']['type']=='DereferenceExpression')
    first=fun(tree,path,'HIST_countFast_wksp',150)['body'][0]
    short,other = branch(first,('<','sourceSize',1500))
    assert other is None
    invoke=returned(short)
    args=call(invoke,'HIST_count_simple')
    assert [ident(a) for a in args] == ['count','maxSymbolValuePtr','source','sourceSize']
    assert pos(target(tree,invoke['callee']))[:2] == (str(path),39)
    return ['HIST_count_simple','HIST_countFast_wksp']


FRESH = {'yaml':('src/node_data.cpp',yaml), 'abseil':('absl/strings/ascii.cc',abseil),
         'draco':('src/draco/core/decoder_buffer.cc',draco), 'zstd':('lib/compress/hist.c',zstd)}
