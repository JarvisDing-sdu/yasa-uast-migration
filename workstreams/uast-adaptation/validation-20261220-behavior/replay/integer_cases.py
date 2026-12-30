"""Numeric readout specifications. Each N | expr becomes observe_integer(expr, __LINE__).
Expected values are present only in the plan, never passed to the observer.
"""
from textwrap import dedent
import re

def emit(name,lang,body,extra=''):
    line='void observe_integer(int,int);'
    lines=[('extern "C" ' if lang=='cpp' else '')+line]
    if extra: lines.extend(dedent(extra).strip().splitlines())
    lines.append('int main(void){')
    expected=[]
    for line in dedent(body).strip().splitlines():
        m=re.fullmatch(r'(\d+) \| (.+)',line.strip())
        if m:
            expected.append((len(lines)+1,int(m[1])))
            line='observe_integer('+m[2]+',__LINE__);'
        lines.append('    '+line)
    lines+=['    return 0;', '}']
    return name+'-'+lang,lang,'\n'.join(lines)+'\n',expected

def programs(group):
    if group=='calibration':
        for lang in ('c','cpp'):
            yield emit('literal',lang,"""
                int x=73,y=0;
                7 | 7
                73 | x
                0 | y
                y=x;
                x=18;
                18 | x
                73 | y
                0 | 0
            """)
        return
    if group=='readback':
        yield from readback()
        return
    if group=='unseen':
        yield from unseen()
        return
    raise ValueError(group)

def readback():
    pair='struct Pair { int x,y; };'
    common={
        'arithmetic-location':("""
            int a[6]={11,22,33,44,55,66};
            int i=1;
            int *q=&a[1+i++*2];
            2 | i
            44 | *q
            *q=81;
            81 | a[3]
            33 | q[-1]
            q+=-i;
            22 | *q
            q[1]=0;
            0 | a[2]
            11 | a[0]
            81 | a[3]
        """,''),
        'counter-address':("""
            int slots[4]={31,32,33,34};
            int n=0;
            int *start=offset(slots,n++);
            1 | n
            32 | *start
            int *other=offset(slots,++n);
            2 | n
            34 | *other
            *start=*other;
            *other=0;
            31 | slots[0]
            34 | slots[1]
            33 | slots[2]
            0 | slots[3]
        ""","int *offset(int *p,int n){return &p[n+1];}"),
        'conditional-result':("""
            int a[2]={73,18},b[2]={48,90};
            int choose_left=0;
            int *p=select_pair(choose_left,a,b);
            48 | *p
            p[1]=a[1];
            18 | b[1]
            18 | a[1]
            choose_left=1;
            int *q=select_pair(choose_left,a,b);
            q[0]=0;
            0 | a[0]
            48 | b[0]
            48 | *p
        ""","int *select_pair(int left,int *x,int *y){return left?x:y;}"),
        'address-and-return':("""
            struct Pair p={27,19},q={9,8};
            int *slot=&p.y;
            19 | swap_out(slot,q.x)
            27 | p.x
            9 | p.y
            9 | q.x
            9 | swap_out(&q.x,0)
            0 | q.x
            9 | *slot
            8 | q.y
        """,pair+"\nint swap_out(int *p,int n){int old=*p;*p=n;return old;}"),
        'copy-and-move':("""
            struct Pair p={29,17};
            struct Pair q=change(p);
            29 | p.x
            17 | p.y
            17 | q.x
            0 | q.y
            q.y=p.x;
            p.x=90;
            29 | q.y
            90 | p.x
        """,pair+"\nstruct Pair change(struct Pair p){p.x=p.y;p.y=0;return p;}"),
        'counted-reorder':("""
            int left[3]={51,82,63},right[3]={0,0,0};
            for(int i=0;i<3;++i){right[i]=left[2-i];}
            left[0]=0;
            63 | right[0]
            82 | right[1]
            51 | right[2]
            0 | left[0]
            82 | left[1]
            63 | left[2]
        """,''),
        'callback-write':("""
            int x[3]={65,32,19};
            store(assign,x,1,44);
            65 | x[0]
            44 | x[1]
            19 | x[2]
            store(assign,x,0,x[1]);
            store(assign,x,1,0);
            44 | x[0]
            0 | x[1]
            19 | x[2]
        ""","""
            void assign(int *p,int v){*p=v;}
            void store(void (*f)(int*,int),int *p,int i,int v){f(&p[i],v);}
        """),
        'postfix-side-effects':("""
            int a=17,b=29;
            int x=0;
            int y=x?a++:b++;
            17 | a
            30 | b
            29 | y
            x=1;
            y=x?++a:++b;
            18 | y
            18 | a
            30 | b
        """,'')
    }
    cpp={
        'const-and-copy':("""
            int cells[2]={97,44};
            int i=0;
            const int &live=entry(cells,i++);
            const int &snap=by_value(cells,0);
            1 | i
            97 | snap
            cells[0]=16;
            16 | live
            97 | snap
            entry(cells,i)=0;
            16 | live
            0 | cells[1]
        ""","int &entry(int *p,int i){return p[i];}\nint by_value(int *p,int i){return p[i];}"),
        'duplicate-position':("""
            int cells[3]={52,52,52};
            int i=1;
            write_pair(cells[i++],cells[0]);
            2 | i
            91 | cells[0]
            8 | cells[1]
            52 | cells[2]
            write_pair(cells[2],cells[2]);
            91 | cells[2]
            8 | cells[1]
        """,'void write_pair(int &x, int &y){x=8;y=91;}'),
        'two-vector-receivers':("""
            std::vector<int> p(3),q(3);
            p[0]=19;
            q.at(0)=0;
            p.at(1)=36;
            int &x=p.operator[](0);
            int &y=q[0];
            19 | x
            0 | y
            move_value(x,y);
            0 | p.at(0)
            19 | q.at(0)
            36 | p[1]
            19 | y
        """,'#include <vector>\nvoid move_value(int &x,int &y){y=x;x=0;}'),
        'array-checked-alias':("""
            std::array<int,3> p={{45,56,67}};
            int i=1;
            int &x=p.at(i++);
            2 | i
            56 | x
            p[1]=p[2];
            67 | x
            x=0;
            0 | p.at(1)
            67 | p[2]
            45 | p[0]
        """,'#include <array>'),
        'overloaded-result':("""
            int n=47;
            Value a(8),b(&n);
            8 | a.x
            47 | b.x
            n=0;
            0 | n
            47 | b.x
            Value c=b;
            b.x=4;
            47 | c.x
            4 | b.x
        """,'struct Value {int x; explicit Value(int a):x(a){} explicit Value(int *p):x(*p){} };'),
        'write-reference-to-object':("""
            Pair a={5,12},b={7,41};
            int &r=a.x;
            update(a,b);
            41 | r
            12 | a.y
            7 | b.x
            41 | b.y
            b.y=0;
            41 | a.x
            0 | b.y
        """,pair+'\nvoid update(Pair &x,Pair y){x.x=y.y;y.y=2;}'),
        'rebound-pointer':("""
            int a=10,b=12;
            int *p=&a;
            int &r=*p;
            int &s=r;
            p=&b;
            change(s);
            72 | a
            12 | b
            12 | *p
            72 | r
            r=0;
            0 | a
            0 | s
            12 | b
        """,'void change(int &x){x=72;}')
    }
    for language in ('c','cpp'):
        for name,(body,prelude) in (common if language=='c' else {**common,**cpp}).items():
            yield emit(name,language,body,prelude)

def unseen():
    """A second, fixed challenge. Vary data and shape without inspecting any result."""
    from random import Random
    def array(items):
        return '{'+','.join(map(str,items))+'}'
    def probes(name,items):
        return '\n'.join(f'{v} | {name}[{i}]' for i,v in enumerate(items))
    for trial in (0,1):
        rng=Random(20261220+trial)
        length=(4,8)[trial]
        nums=rng.sample(range(11,982),length)
        a,b,c,d=nums[:4]
        for lang in ('c','cpp'):
            name=lambda s:s+'-'+str(trial)
            yield emit(name('reverse-fill'),lang,f"""
                int a[]={array(nums)};
                int tmp=a[{length-1}];
                for(int j={length-1};j>0;--j) a[j]=a[j-1];
                a[0]=tmp;
                {probes('a',[nums[-1],*nums[:-1]])}
                {nums[-1]} | tmp
            """)
            yield emit(name('walk-cursors'),lang,f"""
                int a[]={array(nums)}, b[{length+1}]={{0}};
                int *next=a, *tail=&b[{length}];
                for(int k=0;k!={length};k++) *--tail=*next++;
                *tail=0;
                {probes('b',[0,*nums[-2::-1],0])}
                {nums[-1]} | next[-1]
                {a} | a[0]
            """)
            yield emit(name('selected-alias'),lang,f"""
                int pair[2]={array([a,b])}, alt[2]={array([c,d])};
                int which={trial};
                int *pick=choose_one(alt,pair,which);
                {c if trial else b} | *pick
                int old=*pick;
                *pick=0;
                {c if trial else b} | old
                {a} | pair[0]
                {b if trial else 0} | pair[1]
                {0 if trial else c} | alt[0]
                {d} | alt[1]
            """,'int *choose_one(int *p,int *q,int first){return first ? &p[0] : &q[1];}')
            yield emit(name('struct-with-link'),lang,f"""
                int left={a},right={b};
                struct Cell original={{&left,{c}}};
                struct Cell tmp=original;
                original.loc=&right;
                *tmp.loc={d};
                tmp.n=0;
                {d} | left
                {b} | right
                {d} | *tmp.loc
                {b} | *original.loc
                {c} | original.n
                0 | tmp.n
            """,'struct Cell { int *loc; int n; };')
            yield emit(name('mixed-updates'),lang,f"""
                int x={a}, y={b}, select={trial};
                int old=select ? y++ : x++;
                int changed=select ? ++x : ++y;
                {b if trial else a} | old
                {a+1 if trial else b+1} | changed
                {a+1} | x
                {b+1} | y
                {trial} | select
            """)
        yield emit(name('selection-via-method'),'cpp',f"""
            Box origin({a}), save=origin;
            origin.set({b});
            {a} | save.get()
            {b} | origin.get()
            save.set(0);
            0 | save.value
            {b} | origin.value
        ""","""
            struct Box {
                int value;
                explicit Box(int x):value(x){}
                int get() const {return value;}
                void set(int n){value=n;}
            };
        """)
        yield emit(name('cv-elements'),'cpp',f"""
            std::vector<int> first(3), second(3);
            first.at(1)={a};
            second[1]={b};
            const int &ref=first.at(1);
            int snap=first[1];
            first.operator[](1)=second.at(1);
            {a} | snap
            {b} | ref
            second.at(1)=0;
            0 | second[1]
            {b} | ref
            first[1]={c};
            {c} | ref
        """,'#include <vector>')
        yield emit(name('reference-return-index'),'cpp',f"""
            int a[]={array([a,b,c,d])};
            int i={trial};
            int &slot=from_index(a,i++);
            int copy=slot;
            rewrite(slot,a[3]);
            {trial+1} | i
            {nums[trial]} | copy
            {d} | slot
            a[3]=0;
            {d} | a[{trial}]
            {nums[trial+1]} | a[i]
            0 | a[3]
        """,'int &from_index(int *p,int i){return p[i];}\nvoid rewrite(int &slot,int x){slot=x;}')
        yield emit(name('nested-alias'),'cpp',f"""
            struct Pair a={{{a},{b}}}, b={{{c},{d}}};
            int &slot=a.y;
            int *p=&slot;
            replace(b.x,slot);
            {b} | b.x
            0 | *p
            0 | a.y
            {a} | a.x
            {d} | b.y
            *p={c};
            {c} | slot
            {c} | a.y
            {b} | b.x
        """,'struct Pair {int x,y;};\nvoid replace(int &out,int &in){out=in;in=0;}')
        yield emit(name('copy-body'),'cpp',f"""
            Adjust a({a},{b}), b(a);
            {a} | a.left
            {b} | a.right
            {b} | b.left
            {a} | b.right
            a.left=0;
            {a} | b.right
            0 | a.left
        ""","""
            struct Adjust {
                int left,right;
                Adjust(int x,int y):left(x),right(y){}
                Adjust(const Adjust &other):left(other.right),right(other.left){}
            };
        """)
