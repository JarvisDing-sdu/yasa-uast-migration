"""Source-level read/write witnesses. Kept separate from the diagnostic counts."""
from pathlib import Path
from freeze import D
from check_projects import fun, op, call, member, kind, ident, name, returned, pos, unwrap_cast

def val(n, x):
    assert n['type']=='Literal' and n['value']==x

def this(n):
    assert n['type']=='ThisExpression'

def ref(n, x):
    assert n['type']=='Identifier' and n['name']==x

def body(n):
    return n['body'] if n['type']=='ScopedStatement' else [n]

def arg(n):
    assert n['type']=='ExpressionStatement'
    return n['expression']

def assign(n):
    return op(arg(n),'=')

def deflate(t,f):
    a,b=op(returned(fun(t,f,'libdeflate_zlib_compress_bound')),'+')
    header,checksum=op(a,'+')
    val(header,2)
    val(checksum,4)
    obj,size=call(b,'libdeflate_deflate_compress_bound')
    ref(obj,'c')
    ref(size,'in_nbytes')
    return ['libdeflate_zlib_compress_bound']

def qhull(t,f):
    expr=returned(fun(t,f,'value',44))
    assert expr['type']=='ConditionalExpression'
    neg,end=op(expr['test'],'||')
    idx,zero=op(neg,'<')
    ref(idx,'idx')
    val(zero,0)
    idx,limit=op(end,'>=')
    ref(idx,'idx')
    assert not call(limit,'count')
    this(limit['callee']['object'])
    ref(expr['consequent'],'defaultValue')
    sub=expr['alternative']
    i,=call(sub,'operator[]')
    ref(i,'idx')
    receiver=sub['callee']['object']
    assert receiver['type']=='DereferenceExpression'
    this(receiver['argument'])
    branch,=body(fun(t,f,'append',74))
    assert branch['type']=='IfStatement' and not branch.get('alternative')
    ref(branch['test'],'c')
    init,loop=body(branch['consequent'])
    ref(init['id'],'p')
    ref(init['init'],'c')
    assert loop['type']=='ForStatement'
    counter,bound=op(loop['test'],'<')
    ref(counter,'i')
    ref(bound,'pointDimension')
    statement,=body(loop['body'])
    push=arg(statement)
    deref,=call(push,'push_back')
    this(member(push['callee']['object'],'coordinate_array'))
    assert deref['type']=='DereferenceExpression'
    inc=deref['argument']
    assert inc['type']=='UnaryExpression' and inc['operator']=='++' and inc['isSuffix'] is True
    ref(inc['argument'],'p')
    assert len(kind(push,'UnaryExpression'))==1
    return ['Coordinates::value','Coordinates::append']

def flac(t,f):
    checks=[]
    for leaf,getter,setter in [('sample_rate',265,325),('channels',271,332)]:
        write,=kind(fun(t,f,'set_'+leaf,setter),'AssignmentExpression')
        lhs,rhs=op(write,'=')
        ref(rhs,'value')
        read=returned(fun(t,f,'get_'+leaf,getter))
        for node in (lhs,read):
            for field in [leaf,'stream_info','data','object_']:
                node=member(node,field)
            this(node)
        checks.extend(['StreamInfo::set_'+leaf,'StreamInfo::get_'+leaf])
    return checks

def glog(t,f):
    checks=[]
    for fn,line,method,param in [('SetLogDestination',717,'SetBasename','base_filename'),
                                  ('SetLogSymlink',725,'SetSymlinkBasename','symlink_basename')]:
        statements=body(fun(t,f,fn,line))
        last=arg(statements[-1])
        value,=call(last,method)
        ref(value,param)
        destination=member(last['callee']['object'],'fileobject_')
        sev,=call(destination,'log_destination')
        ref(sev,'severity')
        checks.append('LogDestination::'+fn)
    return checks

def pugixml(t,f):
    decl,branch=body(fun(t,f,'append_attribute',1346))
    ref(decl['id'],'head')
    ref(member(decl['init'],'first_attribute'),'node')
    assert branch['type']=='IfStatement'
    ref(branch['test'],'head')
    init,*writes=body(branch['consequent'])
    ref(init['id'],'tail')
    ref(member(init['init'],'prev_attribute_c'),'head')
    def check(statements,expect):
        for stmt,(base,field,value) in zip(statements,expect,strict=True):
            left,right=assign(stmt)
            ref(member(left,field),base)
            ref(right,value)
    check(writes,[('tail','next_attribute','attr'),('attr','prev_attribute_c','tail'),('head','prev_attribute_c','attr')])
    check(body(branch['alternative']),[('node','first_attribute','attr'),('attr','prev_attribute_c','attr')])
    return ['append_attribute']

def opensubdiv(t,f):
    statement,=body(fun(t,f,'UpdateData'))
    dst,src,size=call(arg(statement),'memcpy')
    ref(src,'src')
    pointer,displacement=op(dst,'+')
    this(member(pointer,'_cpuBuffer'))
    first,width=op(displacement,'*')
    ref(first,'startVertex')
    this(member(width,'_numElements'))
    count,stride=op(size,'*')
    getter,length=op(count,'*')
    ref(length,'numVertices')
    assert not call(getter,'GetNumElements')
    this(getter['callee']['object'])
    assert not call(stride,'sizeof')
    typ,=stride['_meta']['typeArguments']
    ref(typ['id'],'float')
    checks=['UpdateData']
    for fn,field in [('GetNumElements','_numElements'),('GetNumVertices','_numVertices'),('BindCpuBuffer','_cpuBuffer')]:
        this(member(returned(fun(t,f,fn)),field))
        checks.append(fn)
    return ['CpuVertexBuffer::'+n for n in checks]

def leptonica(t,f):
    statements=body(fun(t,f,'boxGetGeometry'))
    assert len(statements)==10
    for i,field in enumerate('xywh'):
        key='p'+field
        for start in (0,5):
            branch=statements[i+start]
            assert branch['type']=='IfStatement' and not branch.get('alternative')
            ref(branch['test'],key)
            write,=body(branch['consequent'])
            left,right=assign(write)
            assert left['type']=='DereferenceExpression'
            ref(left['argument'],key)
            if start:
                ref(member(right,field),'box')
            else:
                val(right,0)
    guard=statements[4]
    assert guard['type']=='IfStatement' and guard['test']['operator']=='!' and not guard.get('alternative')
    ref(guard['test']['argument'],'box')
    assert len(kind(guard['consequent'],'ReturnStatement'))==1
    assert statements[-1]['type']=='ReturnStatement'
    val(statements[-1]['argument'],0)
    return ['boxGetGeometry']

def exr(t,f):
    methods=[n for n in kind(t,'FunctionDefinition') if name(n.get('id') or {})=='operator=' and
             pos(n)[0]==str(f) and 80 <= pos(n)[1] < 105]
    assert len(methods)==2
    for fn,move in zip(sorted(methods,key=lambda n:pos(n)[1]),[False,True]):
        assert ('&&' in fn['_meta']['clang']['type'])==move
        branch,ret=body(fn['body'])
        assert branch['type']=='IfStatement' and not branch.get('alternative')
        obj,addr=op(branch['test'],'!=')
        this(obj)
        assert addr['type']=='ReferenceExpression'
        ref(addr['argument'],'be')
        for write,field in zip(body(branch['consequent']),['_message','_stackTrace'],strict=True):
            e=arg(write)
            if e['type']=='AssignmentExpression':
                left,right=op(e,'=')
            else:
                args=call(e,'operator=')
                if len(args)==1:
                    left=e['callee']['object']
                    right,=args
                else:
                    left,right=args
            this(member(left,field))
            if move:
                assert name(right['callee']).split('::')[-1]=='move'
                right,=right['arguments']
            ref(member(right,field),'be')
        assert ret['type']=='ReturnStatement' and ret['argument']['type']=='DereferenceExpression'
        this(ret['argument']['argument'])
    return ['BaseExc::operator=(const&)','BaseExc::operator=(&&)']

CASES={
 'deflate':('lib/zlib_compress.c',deflate),
 'qhull':('src/libqhullcpp/Coordinates.cpp',qhull),
 'flac':('src/libFLAC++/metadata.cpp',flac),
 'glog':('src/logging.cc',glog),
 'pugixml':('src/pugixml.cpp',pugixml),
 'opensubdiv':('opensubdiv/osd/cpuVertexBuffer.cpp',opensubdiv),
 'leptonica':('src/boxbasic.c',leptonica),
 'exr':('src/lib/Iex/IexBaseExc.cpp',exr),
}

def mesh(t,f):
    def element(node,base,index):
        assert node['type']=='MemberAccess' and node['computed']
        ref(node['object'],base)
        ref(node['property'],index)
    def increment(node):
        assert node['type']=='UnaryExpression' and node['operator']=='++' and node['isSuffix'] is True
        ref(node['argument'],'next_vertex')
    def single_write(tree,target):
        for w in kind(tree,'AssignmentExpression'):
            if w['left']['type']=='Identifier' and w['left']['name']==target:
                yield w
    names=['meshopt_optimizeVertexFetchRemap','meshopt_optimizeVertexFetch']
    for index, fn in enumerate(names):
        tree=fun(t,f,fn)
        loop,=kind(tree,'ForStatement')
        i,limit=op(loop['test'],'<')
        ref(i,'i')
        ref(limit,'index_count')
        index_init,=[n['init'] for n in kind(loop,'VariableDeclaration') if name(n['id'])=='index']
        element(index_init,'indices','i')
        guard,=kind(loop,'IfStatement')
        left,right=op(guard['test'],'==')
        assert right['operator']=='~' and right['argument']['value']==0
        if index==0:
            element(left,'destination','index')
            update,=kind(guard,'AssignmentExpression')
            field,expr=op(update,'=')
            element(field,'destination','index')
        else:
            var,=[n for n in kind(loop,'VariableDeclaration') if name(n['id'])=='remap']
            assert '&' in var['_meta']['clang']['type']
            assert var['_meta']['clangElementReference'] is True
            element(var['init'],'vertex_remap','index')
            ref(left,'remap')
            update,=single_write(guard,'remap')
            _,expr=op(update,'=')
            store,=[n for n in kind(loop,'AssignmentExpression') if n['left']['type']=='MemberAccess']
            dest,src=op(store,'=')
            element(dest,'indices','i')
            ref(src,'remap')
            binding = var['id']['_meta']['clangDeclarationId']
            assert all(x['_meta']['clangDeclarationId']==binding for x in (left,update['left'],src))
            assert pos(store)[1]>pos(update)[1]
        increment(expr)
        # The second function owns a local allocator. Its destructor is
        # represented by a finally block around the loop and the return.
        tail=body(tree)[-1]
        if index==1:
            assert tail['type']=='TryStatement' and not tail['handlers']
            cleanup,=kind(tail['finalizer'],'CallExpression')
            member(cleanup['callee'],'~meshopt_Allocator')
            assert loop in body(tail['body'])
            tail=body(tail['body'])[-1]
        result,=kind(tree,'ReturnStatement')
        assert tail is result
        ref(result['argument'],'next_vertex')
    return names

CASES['mesh']=('src/vfetchoptimizer.cpp',mesh)
