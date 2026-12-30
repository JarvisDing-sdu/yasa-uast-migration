"""Independent checks for the source contracts recorded in heldout.md.

Run through check_projects.py. Only fields needed for each contract are read.
"""
from check_projects import fun, ident, pos, returned, unwrap_cast

def expr(n):
    n = unwrap_cast(n)
    ty = n['type']
    if ty == 'Literal':
        assert type(n['value']) in (int, float)
        return n['value']
    if ty == 'Identifier':
        return ident(n)
    if ty == 'ThisExpression':
        return 'this'
    if ty in ('AssignmentExpression', 'BinaryExpression'):
        return n['operator'], expr(n['left']), expr(n['right'])
    if ty == 'MemberAccess':
        return '[]' if n['computed'] else '.', expr(n['object']), expr(n['property'])
    if ty == 'DereferenceExpression':
        return '*', expr(n['argument'])
    if ty == 'UnaryExpression':
        assert not n.get('isSuffix')
        return n['operator'], expr(n['argument'])
    if ty == 'CallExpression':
        return ('call',expr(n['callee']),*(expr(a) for a in n['arguments']))
    if ty == 'NewExpression':
        assert n['_meta']['clang']['kind'] == 'CXXConstructExpr'
        arg, = n['arguments']
        return ('copy',ident(n['callee']),expr(arg))
    raise AssertionError(ty)

def branch(node, test):
    assert node['type'] == 'IfStatement'
    assert expr(node['test']) == test, (expr(node['test']),test)
    return node['consequent'], node.get('alternative')

def writes_then_return(block, writes, value):
    *prefix, ret = block['body']
    assert len(prefix) == len(writes) and ret['type'] == 'ReturnStatement'
    for stmt, expected in zip(prefix,writes):
        assert stmt['type']=='ExpressionStatement' and stmt['expression']['type']=='AssignmentExpression'
        assert expr(stmt['expression']) == expected, (expr(stmt['expression']),expected)
    assert expr(ret['argument']) == value, (expr(ret['argument']),value)

def opus(tree,path):
    a,b = ('[]','data',0), ('[]','data',1)
    cond, = fun(tree,path,'encode_size',140)['body']
    short,long=branch(cond,('<','size',252))
    writes_then_return(short,[('=',a,'size')],1)
    writes_then_return(long,[('=',a,('+',252,('&','size',3))),
                             ('=',b,('>>',('-','size',a),2))],2)
    cond, = fun(tree,path,'parse_size',153)['body']
    dest = ('*','size')
    for test,val,result in [(('<','len',1),('-',1),('-',1)),
                            (('<',a,252),a,1),
                            (('<','len',2),('-',1),('-',1))]:
        part,cond=branch(cond,test)
        writes_then_return(part,[('=',dest,val)],result)
    writes_then_return(cond,[('=',dest,('+',('*',4,b),a))],2)
    return ['encode_size','parse_size']

def poco(tree,path):
    seen=[]
    for line,operator,parameter in [(105,'+=','d'),(112,'-=','d'),
                                    (131,'+=','microSeconds'),(138,'-=','microSeconds')]:
        symbol='operator'+operator
        body=fun(tree,path,symbol,line)
        rhs=('.','d','_span') if parameter=='d' else parameter
        writes_then_return(body,[(operator,('.','this','_span'),rhs)],('*','this'))
        assert pos(body['body'][0]) == (str(path),line+2)
        assert pos(body['body'][1]) == (str(path),line+3)
        seen.append(f'{symbol}({parameter})@{line}')
    return seen

def benchmark(tree,path):
    def method(owner,member):
        return ('call',('.',owner,member))

    def choose(n, test, expected):
        yes,no=branch(n,test)
        assert no is None and yes['type']=='ReturnStatement'
        value=expr(returned(yes))
        assert value==expected,(value,expected)

    def decl(n,expected):
        assert n['type']=='VariableDeclaration' and ident(n['id'])==expected
        return unwrap_cast(n['init'])

    size=method('v','size')
    start=method('copy','begin')
    end=method('copy','end')
    empty,normal=fun(tree,path,'StatisticsMean')['body']
    choose(empty,method('v','empty'),0)
    product=expr(returned(normal))
    assert product==('*',('call','StatisticsSum','v'),('/',1,size)),product

    tiny,copy,center,nth,odd,second,even=fun(tree,path,'StatisticsMedian')['body']
    choose(tiny,('<',size,3),('call','StatisticsMean','v'))
    init=decl(copy,'copy')
    assert expr(init)==('copy','std::vector<double>','v')
    middle=expr(decl(center,'center'))
    assert middle==('call','operator+',start,('/',size,2)),middle
    # Clang represents passing this iterator by value with its copy constructor.
    iterator=('copy','__gnu_cxx::__normal_iterator<double *, std::vector<double>>','center')
    select=expr(nth['expression'])
    assert select==('call','nth_element',start,iterator,end),select
    point=('call','operator*','center')
    choose(odd,('==',('%',size,2),1),point)
    maximum=expr(decl(second,'center2'))
    assert maximum==('call','max_element',start,iterator),maximum
    result=expr(returned(even))
    assert result==('/',('+',point,('call','operator*','center2')),2),result
    return ['StatisticsMean','StatisticsMedian']

HELD={'opus':('src/opus.c',opus),
      'benchmark':('src/statistics.cc',benchmark),
      'poco':('Foundation/src/Timespan.cpp',poco)}
