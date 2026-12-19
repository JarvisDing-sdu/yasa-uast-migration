"""First-use language contracts for independent.md. No project-specific code in the mapper."""
from check_projects import fun, ident, pos, kind, member, op, call, returned, unwrap_cast, name
from holdout import expr, branch


def at(tree, ty, lineno, callee=None):
    n, = [e for e in kind(tree, ty) if pos(e)[1] == lineno and
          (not callee or name(e['callee']) == callee)]
    return n


def ptr(n):
    assert n['type'] == 'ReferenceExpression', n['type']
    return n['argument']


def assign(t, line):
    lhs, rhs = op(at(t, 'AssignmentExpression', line), '=')
    return lhs, unwrap_cast(rhs)


def subcall(t, line, who, what):
    c = at(t, 'CallExpression', line, what)
    assert name(member(c['callee'], what)) == who
    return c['arguments']


def local(t, what):
    v, = [v for v in kind(t,'VariableDeclaration') if name(v['id']) == what]
    return unwrap_cast(v['init'])


def libzip(t, path):
    first = fun(t, path, 'zip_source_seek')
    for fld, line in [('offset',50), ('whence',51)]:
        lhs, rhs = assign(first,line)
        assert ident(member(lhs,fld)) == 'args' and ident(rhs) == fld
    check = at(first,'IfStatement',53)
    invoked, zero = op(check['test'],'<')
    src, ref, size, cmd = call(invoked, '_zip_source_call')
    assert ident(src) == 'src' and ident(ptr(ref)) == 'args' and expr(zero) == 0
    lhs, rhs = assign(first,57)
    assert ident(member(lhs,'eof')) == 'src' and expr(rhs) == 0
    assert expr(at(first, 'ReturnStatement',58)['argument']) == 0
    second = fun(t,path,'zip_source_seek_compute_offset')
    sw, = kind(second,'SwitchStatement')
    cs = kind(sw,'CaseClause')
    assert len(cs) == 4 and cs[-1].get('test') is None
    for entry, code, line, base in zip(cs,[1,2,0],[73,77,81],['offset','length',None]):
        assert expr(entry['test']) == code and len(kind(entry, 'BreakStatement')) == 1
        lhs,rhs = assign(entry,line)
        assert ident(lhs) == 'new_offset'
        if base:
            left, rhs = op(rhs,'+')
            assert ident(unwrap_cast(left)) == base
        assert ident(member(rhs,'offset')) == 'args'
    error,reason,zero = call(at(cs[-1],'CallExpression',85), 'zip_error_set')
    assert ident(error) == 'error' and expr(zero) == 0 and expr(returned(cs[-1])) in [-1,('-' ,1)]
    assert ident(at(second,'ReturnStatement',94)['argument']) == 'new_offset'
    return ['zip_source_seek','zip_source_seek_compute_offset']


def brotli(t, path):
    init = fun(t,path,'BrotliInitMemoryManager')
    yes, no = branch(at(init,'IfStatement',34),('!', 'alloc_func'))
    fields = ('alloc_func','free_func','opaque')
    for arm, line, names in ((yes,35,('BrotliDefaultAllocFunc','BrotliDefaultFreeFunc',0)),(no,39,fields)):
        for i, fld in enumerate(fields):
            left, right = assign(arm,line+i)
            assert ident(member(left,fld)) == 'm' and expr(right) == names[i]
    alloc = fun(t,path,'BrotliBootstrapAlloc')
    yes, no = branch(at(alloc,'IfStatement',172), ('&&',('!','alloc_func'),('!','free_func')))
    assert list(map(ident,call(unwrap_cast(returned(yes)), 'malloc'))) == ['size']
    both, _ = branch(at(no,'IfStatement',174),('&&','alloc_func','free_func'))
    assert list(map(ident,call(unwrap_cast(returned(both)), 'alloc_func'))) == ['opaque','size']
    null = unwrap_cast(at(alloc, 'ReturnStatement',177)['argument'])
    assert null['type'] == 'Literal' and null['value'] in [0, None]
    free = fun(t,path,'BrotliBootstrapFree')
    absent,present = branch(at(free,'IfStatement',181),('!','address'))
    assert not returned(absent)
    for fld in ('free_func','opaque'):
        assert ident(member(local(present, fld),fld)) == 'm'
    assert list(map(ident,call(at(present,'CallExpression',188),'free_func'))) == ['opaque','address']
    return ['BrotliInitMemoryManager','BrotliBootstrapAlloc','BrotliBootstrapFree']


def libzmq(t, path):
    send = fun(t,path,'send',32)
    lock, write, flush, unlock, conditional = send['body']
    assert not subcall(lock,34,'_sync','lock')
    cmd,b = subcall(write,35,'_cpipe','write')
    assert ident(cmd) == 'cmd_' and b['value'] is False
    assert not subcall(flush,36,'_cpipe','flush') and local(flush,'ok') == at(flush,'CallExpression',36)
    assert not subcall(unlock,37,'_sync','unlock')
    signal, _ = branch(conditional,('!', 'ok'))
    assert not subcall(signal,39,'_signaler','send')
    recv = fun(t,path,'recv',42)
    for line in [46,71]:
        arg, = subcall(recv,line,'_cpipe','read')
        assert ident(arg) == 'cmd_'
    for line,val in [(50,False),(68,True)]:
        lhs,rhs = assign(recv,line)
        assert name(lhs) == '_active' and rhs['value'] is val
    timeout, = subcall(recv,54,'_signaler','wait')
    assert ident(timeout) == 'timeout_' and not subcall(recv,61,'_signaler','recv_failable')
    return ['send','recv']


def ebml(t, path):
    read = fun(t,path,'ReadData',48)
    skip,_ = subcall(read,56,'input','setFilePointer')
    assert not call(skip,'GetSize')
    buf, size = subcall(read,61,'input','readFully')
    assert ident(unwrap_cast(buf)) == 'Buffer' and not call(size,'GetSize')
    buf, = subcall(read,64,'b64','Eval')
    assert ident(unwrap_cast(buf)) == 'Buffer'
    lhs,rhs = assign(read,66)
    assert name(lhs) == 'myDate' and any(name(n)=='b64' for n in kind(rhs,'Identifier'))
    # EbmlElement.h:493 supplies SetValueIsSet(bool Set = true).
    default, = call(at(read,'CallExpression',67), 'SetValueIsSet')
    assert default['type'] == 'Literal' and default['value'] is True
    assert not call(at(read,'ReturnStatement',68)['argument'], 'GetSize')
    write = fun(t,path,'RenderData',71)
    b64 = local(write,'b64')
    assert b64['type'] == 'NewExpression' and name(unwrap_cast(b64['arguments'][0])) == 'myDate'
    ref, size = subcall(write,77,'output','writeFully')
    e = ptr(unwrap_cast(ref))
    assert name(member(e['callee'],'endian'))=='b64' and not call(size,'GetSize')
    assert not call(returned(write), 'GetSize')
    return ['ReadData','RenderData']


def glslang(t, path):
    defs = [f for f in kind(t,'FunctionDefinition') if name(f.get('id',{}))=='append' and
            pos(f)[0]==str(path) and pos(f)[1] in (41,61,81,97)]
    assert len(defs) == len({f['_meta']['clang']['mangledName'] for f in defs}) == 4
    p,q,r,s = [fun(t,path,'append',n) for n in [41,61,81,97]]
    null, other = (at(p,'IfStatement',44)[f] for f in ('consequent','alternative'))
    lit, = subcall(null,45,'sink','append')
    assert unwrap_cast(lit)['value'] == '(null)'
    length, = call(at(other,'CallExpression',47,'checkMem'),'checkMem')
    assert ident(call(length,'strlen')[0]) == 's'
    assert list(map(ident,subcall(other,48,'sink','append'))) == ['s']
    assert list(map(ident,call(at(q,'CallExpression',64),'checkMem'))) == ['count']
    assert list(map(ident,subcall(q,65,'sink','append'))) == ['count','c']
    assert list(map(ident,subcall(r,85,'sink','append'))) == ['t']
    data, = subcall(s,101,'sink','append')
    assert name(member(data['callee'],'c_str')) == 't'
    return ['append(char const*)','append(int,char)','append(TPersistString)','append(TString)']


INDEPENDENT = {
    'libzip':('lib/zip_source_seek.c',libzip),
    'brotli':('c/enc/memory.c',brotli),
    'libzmq':('src/mailbox.cpp',libzmq),
    'ebml':('src/EbmlDate.cpp',ebml),
    'glslang':('glslang/MachineIndependent/InfoSink.cpp',glslang),
}
