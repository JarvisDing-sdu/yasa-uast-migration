"""A fixed transfer batch, written after freezing the eighth implementation.

Keep the first score even if an implementation is subsequently changed.
Each case checks a complete update, not a repeated observation of a literal.
"""
from probes import emit

def reserve():
    for lang in ('c','cpp'):
        cpp=lang=='cpp'
        ref,addr,deref=('&','','') if cpp else ('*','&','*')
        for left in (0,1):
            yield emit('channels-'+str(left),lang,f"""
                int low=13,high=17,mode={left};
                int {ref}first=channel(mode,{addr}low,{addr}high);
                int {ref}other=channel(1-mode,{addr}low,{addr}high);
                {deref}first*=3;
                {deref}other-=5;
                {39 if left else 8} | low
                {12 if left else 51} | high
                {39 if left else 51} | {deref}first
                {12 if left else 8} | {deref}other
                {deref}other={deref}first;
                {39 if left else 51} | low
                {39 if left else 51} | high
            """,f'int {ref}channel(int select,int {ref}first,int {ref}last){{return select ? first : last;}}')
        yield emit('pending',lang,f"""
            int storage[]={{99,7,11,13,100}},idx=1;
            int {ref}early=locate(storage,idx++);
            int {ref}late=locate(storage,idx++);
            {deref}late*=4;
            {deref}early+=8;
            int copy={deref}late;
            {deref}locate(storage,idx++)={deref}early;
            4 | idx
            99 | storage[0]
            15 | storage[1]
            44 | storage[2]
            15 | storage[3]
            100 | storage[4]
            44 | copy
        """,f'int {ref}locate(int *buffer,int position){{return {addr}*(position+buffer);}}')
        yield emit('coordinates',lang,f"""
            struct Point a={{6,9}},b={{6,9}};
            int {ref}v=coordinate(&b);
            int {ref}u=coordinate(&a);
            {deref}u*=7;
            {deref}v+=4;
            int cached={deref}u;
            {deref}coordinate(&a)={deref}v;
            10 | a.x
            9 | a.y
            10 | b.x
            9 | b.y
            42 | cached
            10 | {deref}u
            {deref}u=31;
            31 | a.x
            10 | b.x
        """,'struct Point { int x, y; };\n'+f'int {ref}coordinate(struct Point *p){{return {addr}p->x;}}')
        yield emit('writeback',lang,f"""
            int in[]={{19,12,52}},out[]={{4,6,7}},i=0,j=2;
            int value=({deref}slot({addr}out[i++])+=in[j--]);
            1 | i
            1 | j
            56 | value
            56 | out[0]
            6 | out[1]
            52 | in[2]
            {deref}slot({addr}out[i++])*=in[j--];
            2 | i
            0 | j
            72 | out[1]
            7 | out[2]
        """,f'int {ref}slot(int {ref}p){{return p;}}')
        yield emit('reverse-cursor',lang,"""
            int values[]={46,12,13,14},i=3;
            int *old=&*(values+i--);
            int *pivot=&*(values+i--);
            *old+=5;
            *pivot-=5;
            *(pivot-1)=*old;
            1 | i
            46 | values[0]
            19 | values[1]
            8 | values[2]
            19 | values[3]
            19 | *(pivot+1)
        """)
    yield emit('stacked','cpp',"""
        int a=23,b=31;
        int &x=outer(b),&y=outer(a);
        int *px=&outer(b);
        int snapshot=+outer(a);
        outer(x)=81;
        81 | *px
        23 | y
        *px=13;
        outer(y)+=7;
        30 | a
        13 | b
        13 | x
        23 | snapshot
    ""","""
        int &inner(int &);
        int &outer(int &k){return inner(k);}
        int &inner(int &k){return k;}
    """)
    yield emit('temporal','cpp',"""
        int ticks[]={54,52,57},pos=1;
        int &t=next(ticks,pos++);
        const long &fixed=next(ticks,1);
        const int &same=next(ticks,1);
        int saved=+next(ticks,1);
        t-=1;
        2 | pos
        54 | ticks[0]
        51 | ticks[1]
        57 | ticks[2]
        52 | saved
        52 | fixed
        51 | same
    """,'int &next(int *data,int n){return data[n];}')
    for mask in (2,7):
        yield emit('banks-'+str(mask),'cpp',f"""
            int a[]={{9,11,13,15}},b[]={{19,21,23,25}},i=0,j=1,mask={mask};
            int &r=pick(mask&4,a[i++],b[j++]);
            int saved=r;
            r*=2;
            1 | i
            2 | j
            {18 if mask==7 else 9} | a[0]
            {21 if mask==7 else 42} | b[1]
            11 | a[1]
            23 | b[2]
            {9 if mask==7 else 21} | saved
            {18 if mask==7 else 42} | r
        """,'int &pick(int state,int &a,int &b){return state ? a : b;}')
    yield emit('replace-slot','cpp',"""
        int x=1,y=2,z=3,w=4;
        int *items[]={&x,&y,&z};
        int *&r=next(items,0);
        int *copy=r;
        next(items,0)=&w;
        *r+=8;
        12 | w
        12 | *items[1]
        2 | *copy
        3 | *items[2]
        r=&x;
        1 | *items[1]
        12 | w
    """,'int *&next(int **p,int k){return p[1+k];}')
    yield emit('pair-by-address','cpp',"""
        Sample s={3,7},t={3,7};
        int *p=&pick(s);
        int *q=&pick(t);
        int &r=pick(s);
        *q+=2;
        *p+=5;
        3 | s.a
        12 | s.b
        3 | t.a
        9 | t.b
        12 | r
        9 | *q
        r=54;
        54 | *p
        9 | *q
    ""","""
        struct Sample { int a,b; };
        int &pick(Sample &s){return s.b;}
    """)
