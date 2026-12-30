"""Small, independently specified source contracts from further.md."""
from check_projects import fun, ident, kind, member, call, returned, name
from holdout import expr, branch
from feedback.independent import local, ptr


def ternary(n):
    assert n['type']=='ConditionalExpression'
    return tuple(expr(n[k]) for k in ('test','consequent','alternative'))


def imath(t,path):
    channels=('val t p','q val p','p val t','p q val','t p val','val p q')
    for line,fields,ctor in [(16,'xyz','Vec3<double>'),(73,'rgb','Color4<double>')]:
        body=fun(t,path,'hsv2rgb_d',line)
        for variable,field in zip(('hue','sat','val'),fields):
            assert expr(local(body,variable))==('.','hsv',field)
        check,=kind(body,'IfStatement')
        yes,no=branch(check,('==','hue',1))
        assert expr(yes['expression'])==('=','hue',0) and expr(no['expression'])==('*=','hue',6)
        assert expr(local(body,'i'))==('call','floor','hue')
        sw,=kind(body,'SwitchStatement')
        assert ident(sw['discriminant'])=='i' and len(sw['cases'])==6
        for num,(cs,expected) in enumerate(zip(sw['cases'],channels)):
            assert expr(cs['test'])==num
            *writes,stop=cs['body']['body']
            assert stop['type']=='BreakStatement'
            assert [expr(w['expression']) for w in writes]==[('=',v,val) for v,val in zip(fields,expected.split())]
        ret=returned(body)
        assert ret['type']=='NewExpression' and ident(ret['callee'])==ctor
        assert list(map(expr,ret['arguments']))==list(fields)+([('.','hsv','a')] if line==73 else [])
    return ['hsv2rgb_d(Vec3)','hsv2rgb_d(Color4)']


def capnp(t,path):
    for label,operand in [('atTime','time'),('afterDelay',('call','operator+',('.','this','time'),'delay'))]:
        a,b=call(returned(fun(t,path,label)),'newAdaptedPromise')
        assert expr(a)==('call','operator*',('.','this','impl')) and expr(b)==operand
    stmt,=fun(t,path,'timeoutToNextEvent')['body']
    invoked=stmt['argument']
    assert expr(member(invoked['callee'],'map'))==('call',('.','this','nextEvent'))
    closure,=call(invoked,'map')
    assert closure['type']=='FunctionDefinition'
    assert closure['_meta']['cppLambda']['captureSemantics']=='lexical_reference'
    assert [ident(v['id']) for v in closure['parameters']]==['nextTime']
    body=closure['body']
    first,last=kind(body,'IfStatement')
    yes,no=branch(first,('call','operator<=','nextTime','start'))
    assert no is None and expr(returned(yes))==0
    assert expr(local(body,'timeout'))==('call','operator-','nextTime','start')
    assert expr(local(body,'result'))==('call','operator/','timeout','unit')
    mod,z=call(local(body,'roundUp'),'operator>')
    assert expr(mod)==('call','operator%','timeout','unit')
    zero,units=call(z,'operator*')
    assert expr(zero)==0 and units['type']=='NewExpression' and list(map(expr,units['arguments']))==['SECONDS']
    yes,no=branch(last,('>=','result','max'))
    assert expr(returned(yes))=='max' and expr(returned(no))==('+','result','roundUp')
    return ['atTime','afterDelay','timeoutToNextEvent']


def zng(t,path):
    body=fun(t,path,'zng_compress2')['body']
    def get(line):
        result,=[x for x in body if x['_meta']['originalLocation']['start']['line']==line]
        return result
    assert list(map(body.index,map(get,[38,39,45,54,66,67,68])))==sorted(map(body.index,map(get,[38,39,45,54,66,67,68])))
    length=('*','destLen')
    assert expr(get(38)['expression'])==('=','left',length)
    assert expr(get(39)['expression'])==('=',length,0)
    def stream_call(e,target):
        assert e['type']=='AssignmentExpression' and ident(e['left'])=='err' and e['operator']=='='
        address,other=call(e['right'],target)
        assert ident(ptr(address))=='stream'
        return other
    assert ident(stream_call(get(45)['expression'],'zng_deflateInit'))=='level'
    loop=get(54)
    assert loop['type']=='WhileStatement' and loop['isPostTest'] and expr(loop['test'])==('==','err',0)
    assert ternary(stream_call(loop['body']['body'][-1]['expression'],'zng_deflate'))==('sourceLen',0,4)
    assert expr(get(66)['expression'])==('=',length,('.','stream','total_out'))
    ref,=call(get(67)['expression'],'zng_deflateEnd')
    assert ident(ptr(ref))=='stream' and ternary(get(68)['argument'])==(('==','err',1),0,'err')
    args=call(returned(fun(t,path,'zng_compress')),'zng_compress2')
    assert list(map(expr,args))==['dest','destLen','source','sourceLen',('-',1)]
    return ['zng_compress2','zng_compress']


def geos(t,path):
    def invoke(what,*args):return ('call',('.','this',what),*args)
    guard,x,y,ok=fun(t,path,'centre')['body']
    yes,no=branch(guard,invoke('isNull'))
    assert returned(yes)['value'] is False and no is None and ok['argument']['value'] is True
    for stmt,axis in [(x,'X'),(y,'Y')]:
        total=('+',invoke('getMin'+axis),invoke('getMax'+axis))
        assert expr(stmt['expression'])==('=',('.','p_centre',axis.lower()),('/',total,2))
    body=fun(t,path,'intersection')
    guard,*_,assign,ok=body['body']
    empty=('||',invoke('isNull'),('call',('.','env','isNull')))
    yes,no=branch(guard,('||',empty,('!',invoke('intersects','env'))))
    assert returned(yes)['value'] is False and no is None and ok['argument']['value'] is True
    order=('MinX','MaxX','MinY','MaxY')
    for fld in order:
        a,b=('.','this',fld.lower()),('.','env',fld.lower())
        op='>' if fld.startswith('Min') else '<'
        assert ternary(local(body,'int'+fld))==((op,a,b),a,b)
    assert expr(assign['expression'])==('call',('.','result','init'),*('int'+fld for fld in order))
    guard,assign=fun(t,path,'translate')['body']
    yes,no=branch(guard,invoke('isNull'))
    assert returned(yes) is None and no is None
    assert expr(assign['expression'])==invoke('init',*(('+',invoke('get'+fld),'trans'+fld[-1]) for fld in order))
    return ['centre','intersection','translate']


FURTHER={
    'imath':('src/Imath/ImathColorAlgo.cpp',imath),
    'capnp':('c++/src/kj/timer.c++',capnp),
    'zng':('compress.c',zng),
    'geos':('src/geom/Envelope.cpp',geos),
}
