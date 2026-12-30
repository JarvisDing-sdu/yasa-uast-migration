"""Additional challenge set. These cases are never counted as held out after inspection."""
from probes import emit

def edges():
    for branch in (0,1):
        yield emit('indirect-'+str(branch),'cpp',f"""
            int a[]={{19,23,29}},i=0,j=1,flag={branch};
            choose(flag,a[i++],a[j++])=55;
            1 | i
            2 | j
            {55 if branch else 19} | a[0]
            {23 if branch else 55} | a[1]
            29 | a[2]
        """,'int &choose(int k,int &x,int &y){return k ? x : y;}')
        yield emit('evaluations-'+str(branch),'cpp',f"""
            int a[]={{10,20,30}}, i=0,j=1,flag={branch};
            choose(flag | 0,a[i++],a[j++])=17;
            1 | i
            2 | j
            30 | a[2]
        """,'int &choose(int k,int &x,int &y){return k ? x : y;}')
        yield emit('compound-choice-'+str(branch),'cpp',f"""
            int n={branch},a=30,b=40;
            int &c=choose(n,a,b);
            int r=(choose(n,a,b)-=5);
            {25 if branch else 35} | r
            {25 if branch else 35} | c
            {25 if branch else 30} | a
            {40 if branch else 35} | b
        """,'int &choose(bool k,int &x,int &y){return k ? x : y;}')
    for lang in ('c','cpp'):
        c=lang=='c'
        yield emit('single-evaluation',lang,"""
            int a[]={23,23,23,23},i=0;
            int *p=&*(a+i++);
            int *q=&*(a+i++);
            *q+=2;
            *p*=3;
            2 | i
            69 | a[0]
            25 | a[1]
            23 | a[2]
            69 | *p
            25 | *q
        """)
        yield emit('two-receivers',lang,"""
            struct Holder x={4,4},y={4,4};
            int *a=second(&x), *b=second(&y), *c=second(&x);
            *c+=6;
            *b+=2;
            *a+=5;
            4 | x.left
            4 | y.left
            15 | x.right
            6 | y.right
            15 | *a
            6 | *b
            15 | *c
        ""","""
            struct Holder { int left,right; };
            int *second(struct Holder *item){return &item->right;}
        """)
        yield emit('nested-write',lang,"""
            int first=22,second=22;
            int *a=&first,*b=&second;
            int **outer=&a;
            **outer+=3;
            25 | first
            22 | second
            outer=&b;
            **outer-=4;
            25 | *a
            18 | *b
            18 | **outer
        """)
    yield emit('bound-pointer','cpp',"""
        int a=10,b=11,c=12;
        int *p=&a;
        int *&live=pass(p);
        int *copy=pass(p);
        pass(p)=&b;
        11 | *live
        10 | *copy
        live=&c;
        12 | *p
        11 | b
        10 | *copy
    """,'int *&pass(int *&p){return p;}')
    yield emit('index-addr','cpp',"""
        int a[]={17,17,19},i=0;
        int *p=&alias(a[i++]);
        int *q=&alias(a[i++]);
        *p+=9;
        *q+=19;
        2 | i
        26 | a[0]
        36 | a[1]
        19 | a[2]
        36 | *(p+1)
    """,'int &alias(int &x){return x;}')
    yield emit('other-alias','cpp',"""
        int n=2,x=10,y=11;
        int &r=pass(x);
        int &s=pass(r);
        int &t=pass(y);
        pass(s)=19;
        t+=n;
        19 | r
        19 | s
        19 | x
        13 | y
        13 | t
    """,'int &pass(int &p){return p;}')
    yield emit('receiver-cells','cpp',"""
        Record a[]={ {2,4}, {2,4}, {2,4} };
        int i=0,j=0;
        int &live=field(a[i++]);
        field(a[i++])+=3;
        field(a[j++])=33;
        2 | i
        1 | j
        33 | live
        2 | a[0].x
        33 | a[0].y
        7 | a[1].y
        4 | a[2].y
    ""","""
        struct Record { int x,y; };
        int &field(Record &origin){return origin.y;}
    """)
    yield emit('lvalue-snapshot','cpp',"""
        int n=10,m=14;
        const int &live=peek(n);
        const int &copy=+peek(m);
        int value=peek(n);
        n=23; m=25;
        23 | live
        14 | copy
        10 | value
        25 | m
    """,'const int &peek(const int &n){return n;}')
    yield emit('alias-in-argument','cpp',"""
        int n=31,m=32;
        int &a=carry(n);
        write(carry(n),carry(m));
        32 | a
        32 | n
        32 | m
        write(carry(m),7);
        32 | n
        7 | m
    ""","""
        int &carry(int &v){return v;}
        void write(int &out,int val){out=val;}
    """)
