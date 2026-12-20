"""Additional contrasts after the first pass. No expected value is visible to the analyzer."""
from probes import emit

def variants():
    for lang in ('c','cpp'):
        yield emit('saved-fields',lang,"""
            struct Key a={41,59},b={41,59};
            int *original=at(&a),*other=at(&b);
            *original=100;
            100 | a.low
            41 | b.low
            *other=66;
            100 | *original
            66 | *other
            59 | a.high
            59 | b.high
        ""","struct Key{int low,high;};\nint *at(struct Key *x){return &x->low;}")
        yield emit('rewind',lang,"""
            int row[4]={14,8,27,5};
            int n=1;
            int *one=&*(row+n++);
            int *another=&*(one+1);
            8 | *one
            27 | *another
            2 | n
            another[-1]=77;
            77 | *one
            *another=31;
            31 | row[2]
            14 | row[0]
            5 | row[3]
        """)
        yield emit('same-location',lang,"""
            struct Key t={40,19};
            int *a=at(&t),*b=at(&t);
            *a=35;
            35 | *b
            *b=68;
            68 | *a
            19 | t.high
        ""","struct Key{int low,high;};\nint *at(struct Key *x){return &x->low;}")
    identity="int &carry(int &v){return v;}"
    for block,name in (('','global'),('namespace helpers {','namespaced')):
        prefix='helpers::' if block else ''
        extra=block+identity+('}' if block else '')
        yield emit('captured-'+name,'cpp',f"""
            int a[3]={{51,51,51}},i=0;
            int &saved={prefix}carry(a[i++]);
            {prefix}carry(a[i++])=81;
            saved=67;
            2 | i
            67 | a[0]
            81 | a[1]
            51 | a[2]
            67 | saved
        """,extra)
    for number in (0,1):
        yield emit('selected-array-'+str(number),'cpp',f"""
            int a[]={{11,22,33,44}},flag={number};
            int &live=select_one(flag,a);
            select_one(1-flag,a)=60;
            11 | a[0]
            {22 if number else 60} | a[1]
            {60 if number else 33} | a[2]
            {22 if number else 33} | live
            live=78;
            {78 if number else 60} | a[1]
            {60 if number else 78} | a[2]
            44 | a[3]
        ""","int &select_one(int k, int *a){return k ? a[1] : a[2];}")
        yield emit('selected-pointer-'+str(number),'cpp',f"""
            int a=19,b=21,c=77;
            int *x=&a,*y=&b;
            int *&s=choose({number},x,y);
            s=&c;
            {77 if number else 19} | *x
            {21 if number else 77} | *y
            *s=88;
            88 | c
            19 | a
            21 | b
            choose({1-number},x,y)=&a;
            {88 if number else 19} | *x
            {19 if number else 88} | *y
        ""","int *&choose(int k,int *&p,int *&q){return k?p:q;}")
    yield emit('materialized-value','cpp',"""
        int item=5;
        const long &converted=carry(item);
        const int &live=carry(item);
        item=39;
        5 | converted
        39 | live
        39 | item
    """,identity)
    yield emit('delayed-definition','cpp',"""
        int v=81;
        int &r=via(v);
        via(v)=0;
        0 | v
        0 | r
        r=22;
        22 | v
    ""","int &through(int &v);\nint &via(int &v){return through(v);}\nint &through(int &arg){return arg;}")
    for label,expr,helper in [
        ('param','carry(a[i++])',identity),
        ('element','nth(a,i++)','int &nth(int *a,int i){return a[i];}'),
        ('deref','load(&a[i++])','int &load(int *u){return *u;}'),
        ('member','s.cell(i++)','struct Set{int *ptr; int &cell(int i){return ptr[i];}};')
    ]:
        setup='Set s={a};' if label=='member' else ''
        yield emit('address-'+label,'cpp',f"""
            int a[3]={{55,44,33}},i=0;
            {setup}
            int *first=&{expr};
            int *second=&{expr};
            2 | i
            55 | *first
            44 | *second
            *first=93;
            *second=52;
            93 | a[0]
            52 | a[1]
            33 | a[2]
        """,helper)
    yield emit('compound','cpp',"""
        int a[3]={11,12,13},i=0;
        carry(a[i++])+=7;
        1 | i
        18 | a[0]
        12 | a[1]
        13 | a[2]
    """,identity)
    yield emit('shifted-cursor','cpp',"""
        int a[]={6,7,8,9};
        int *base=a+1;
        int &x=cell(base,0);
        x=4;
        cell(base,1)=30;
        6 | a[0]
        4 | a[1]
        30 | a[2]
        9 | a[3]
        4 | x
    ""","int &cell(int *p,int i){return *(i+p);}")
    yield emit('same-constant','cpp',"""
        int a=18,b=18;
        int &u=carry(a),&v=carry(b);
        v=52;
        18 | u
        18 | a
        52 | b
        u=36;
        36 | a
        52 | v
    """,identity)
    yield emit('snapshot-not-alias','cpp',"""
        int a=18,b=18;
        int v=value(a);
        int &u=carry(b);
        a=41;
        u=27;
        18 | v
        41 | a
        27 | b
    """,identity+"\nint value(int &x){return x;}")
    yield emit('reference-shadowing','cpp',"""
        int a=7;
        int &x=carry(a);
        {
            int a=19;
            x=44;
            19 | a
        }
        44 | x
        44 | a
    """,identity)
    yield emit('reference-rebind','cpp',"""
        int a=26,b=83;
        int *p=&a;
        int &first=byPointer(p);
        p=&b;
        int &second=byPointer(p);
        first=37;
        second=18;
        37 | a
        18 | b
        37 | first
        18 | *p
    ""","int &byPointer(int *p){return *p;}")
