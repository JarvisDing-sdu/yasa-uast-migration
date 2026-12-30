"""Prediction and source for repeated observations. The order is part of the contract."""
from textwrap import dedent

def program(name,lang,body,expected,helper=''):
    lines=[('extern "C" ' if lang=='cpp' else '')+'void observe_integer(int,int);']
    sites={}
    def block(source,indent=''):
        for line in dedent(source).strip().splitlines():
            if not line:continue
            if line.lstrip().startswith('@'):
                key,expr=line.lstrip()[1:].split(' ',1)
                assert key not in sites
                sites[key]=len(lines)+1
                line=' '*(len(line)-len(line.lstrip()))+'observe_integer('+expr+',__LINE__);'
            lines.append(indent+line)
    block(helper)
    lines.append('int main(void){')
    block(body,'    ')
    lines+=['    return 0;', '}']
    assert len(expected)>1 and set(k for k,_ in expected)<=set(sites)
    return name+'-'+lang,dict(lang=lang,text='\n'.join(lines)+'\n',sites=sites,
                               expected=[[sites[k],value] for k,value in expected])

def initial():
    values=[17,63,41,7,84,56,29,39]
    contents=','.join(map(str,values))
    for lang in ('c','cpp'):
        for n in (0,1,2,3,5,8):
            # One static line appears n times. Sentinels catch an extra iteration.
            steps=[('first',91)]
            for i,v in enumerate(values[:n]):
                steps.extend([('index',i),('read',v),('copy',v),('clear',0)])
            steps.extend([('begin',values[0] if n else 0),('end',values[n-1] if n else 0),('last',22)])
            yield program('copy-'+str(n),lang,f"""
                int in[8]={{{contents}}},out[8]={{0}};
                @first 91
                for(int i=0;i<{n};++i){{
                    @index i
                    @read in[i]
                    out[i]=in[i];
                    @copy out[i]
                    in[i]=0;
                    @clear in[i]
                }}
                @begin out[0]
                @end out[{max(0,n-1)}]
                @last 22
            """,steps)
        for cond,initial,active,step,order in (
            ('ge',4,'j>=0','j--',[4,3,2,1,0]),
            ('ne',1,'j!=5','++j',[1,2,3,4]),
            ('le',2,'j<=4','j++',[2,3,4]),
            ('gt',5,'j>2','--j',[5,4,3]),
            ('eq',1,'j==1','j++',[1])):
            sequence=[('before',5)]
            for i in order:
                sequence.extend([('index',i),('seen',values[i])])
            sequence.append(('after',values[order[-1]]))
            yield program('walk-'+cond,lang,f"""
                int a[8]={{{contents}}},last=0;
                @before 5
                for(int j={initial};{active};{step}){{
                    @index j
                    last=a[j];
                    @seen last
                }}
                @after last
            """,sequence)
        yield program('postfix-view',lang,f"""
            int a[8]={{{contents}}}, *p=a;
            for(int j=0;j<5;++j){{
                @at *p
                @prior *p++
                @now *p
            }}
            @finish *p
        """,[(k,v) for i in range(5) for k,v in [('at',values[i]),('prior',values[i]),('now',values[i+1])]]+[('finish',values[5])])
        yield program('break-now',lang,f"""
            int a[8]={{{contents}}};
            @before 5
            for(int j=0;j<6;++j){{
                @inside a[j]
                break;
            }}
            @after 34
        """,[('before',5),('inside',17),('after',34)])
        yield program('skip-tail',lang,f"""
            int a[8]={{{contents}}};
            for(int j=0;j<3;++j){{
                @inside a[j]
                continue;
                @skip 42
            }}
            @after 99
        """,[('inside',v) for v in values[:3]]+[('after',99)])
        yield program('return-now',lang,"""
            int v[3]={11,23,19};
            @call1 first(v)
            v[0]=73;
            @call2 first(v)
            @end 33
        """,[('entry',11),('call1',11),('entry',73),('call2',73),('end',33)],"""
            int first(const int *p){
                for(int j=0;j<3;++j){
                    @entry p[j]
                    return p[j];
                }
                return 0;
            }
        """)
        yield program('shared-site',lang,"""
            int a=3,b=5;
            replace(&a,b);
            replace(&a,13);
            replace(&b,a);
            @a a
            @b b
        """,[('old',3),('new',5),('old',5),('new',13),('old',5),('new',13),('a',13),('b',13)],"""
            void replace(int *p,int n){
                @old *p
                *p=n;
                @new *p
            }
        """)
    for reference in (False,True):
        seq=[]
        for x,y in ((36,72),(72,10),(10,0)):
            seq.extend([('x',x),('assigned',y),('prior',y if reference else x)])
        yield program('aliased' if reference else 'copied','cpp',"""
            int n=36;
            assign(n,n,72);
            assign(n,n,10);
            assign(n,n,0);
            @out n
        """,seq+[('out',0)],"""
            void assign(int &v, %s prior,int value){
                @x v
                v=value;
                @assigned v
                @prior prior
            }
        """%('const int &' if reference else 'int'))

