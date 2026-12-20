"""Behavior behind the old two-diagnostic test and nearby counterexamples."""
from probes import emit

def checks():
    for storage in ('char','int'):
        for branch in (0,1):
            yield emit(f'pointer-slots-{storage}-{branch}','cpp',f"""
                {storage} a=10,b=20,c=30,d=40,e=50;
                {storage} *v[]={{&a,&b,&c}};
                int n={branch};
                {storage} *&held=choose(n,v);
                choose(n,v)=&d;
                40 | *held
                {10 if branch else 40} | *v[0]
                {40 if branch else 20} | *v[1]
                30 | *v[2]
                shifted(n,v)=&e;
                40 | *held
                {10 if branch else 40} | *v[0]
                {40 if branch else 50} | *v[1]
                {50 if branch else 30} | *v[2]
                10 | a
                20 | b
                30 | c
            """,f"""
                {storage} *&choose(int i,{storage} **p){{return i ? p[1] : p[0];}}
                {storage} *&shifted(int i,{storage} **p){{return p[i+1];}}
            """)
    for lang in ('c','cpp'):
        c=lang=='c'
        left='*take(&t[i++])' if c else 'take(t[i++])'
        extra='int *take(int *v){return v;}' if c else 'int &take(int &v){return v;}'
        for op,new in (('+=',23),('-=',11),('*=',102)):
            yield emit('store-'+{'+=':'add','-=':'sub','*=':'mul'}[op],lang,f"""
                int t[3]={{17,17,9}}, i=0, delta=6;
                int result=({left} {op} delta);
                1 | i
                {new} | result
                {new} | t[0]
                17 | t[1]
                9 | t[2]
            """,extra)
        yield emit('two-cursors',lang,f"""
            int t[3]={{17,17,9}},i=0,j=2,a[3]={{12,18,3}};
            {left} += a[j--];
            1 | i
            1 | j
            20 | t[0]
            17 | t[1]
            3 | a[2]
        """,extra)
    yield emit('readonly-temporary','cpp',"""
        int a=17, b=17;
        const int &ref=take(a);
        const long &copy=take(b);
        take(a)+=1;
        take(b)+=2;
        18 | ref
        17 | copy
        18 | a
        19 | b
    """,'int &take(int &x){return x;}')
    yield emit('late-refs','cpp',"""
        int a=27, b=27;
        int &r=start(a);
        start(b)=5;
        start(a)=6;
        6 | r
        6 | a
        5 | b
    ""","""
        int &end(int &v);
        int &relay(int &v);
        int &start(int &v){return relay(v);}
        int &relay(int &v){return end(v);}
        int &end(int &v){return v;}
    """)
    yield emit('only-literal-index','cpp',"""
        int a[]={3,4,5};
        int &cur=peek(a);
        peek(a)=31;
        3 | a[0]
        31 | cur
        31 | a[1]
        5 | a[2]
    """,'int &peek(int *p){return p[1];}')
    yield emit('same-name-overloads','cpp',"""
        int first=41,last=42;
        int &r=which(first);
        which(&last)=19;
        41 | first
        41 | r
        19 | last
        which(first)=8;
        8 | first
        8 | r
        19 | last
    ""","""
        int &which(int &p){return p;}
        int &which(int *p){return *p;}
    """)
