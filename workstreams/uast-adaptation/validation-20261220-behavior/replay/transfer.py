"""Second collection. Different combinations and counterexamples to the first fixes."""
from cases import main,unit

def transfer():
    pair='struct Pair { char *a; char *b; };'
    put='void set_to(char *&place, char *v) { place=v; }'
    common={
        'address-offset':main("""
            char *items[5]={0,0,0,0,0};
            int i=1;
            char **p=&items[i+1];
            *p=value_b();
            p[-1]=value_a();
            _| items[0]
            A| items[1]
            B| items[2]
            B| p[0]
            p-=1;
            *p=0;
            _| items[1]
            B| p[1]
        """),
        'index-variable':main("""
            int k=2;
            char *cells[5]={0,0,0,0,0};
            cells[k*2]=value_a();
            cells[k-1]=value_b();
            char **back=&cells[3];
            B| back[-k]
            A| back[1]
            _| back[0]
            back+=-k;
            B| *back
            *back=0;
            _| cells[1]
            A| cells[4]
        """),
        'repeated-updates':main("""
            char *xs[5]={0,0,0,0,0};
            int at=0;
            xs[at++ + 1]=value_a();
            xs[at++ + 1]=value_b();
            A| xs[1]
            B| xs[2]
            _| xs[3]
            B| xs[at]
            xs[at-1]=0;
            _| xs[1]
            B| xs[2]
        """),
        'return-and-write':main("""
            char *list[4]={0,0,0,0};
            int n=1;
            char **p=shifted(list,n);
            char **q=shifted(list,0);
            *p=value_a();
            *q=value_b();
            A| list[2]
            B| list[1]
            _| list[0]
            A| *shifted(list,1)
            *shifted(list,n)=0;
            _| *p
            B| *q
        ""","char **shifted(char **a,int key) { return &a[key+1]; }"),
        'two-arrays':main("""
            char *one[4]={0,0,0,0}, *two[4]={0,0,0,0};
            int n=1;
            char **p=one+2, **q=two+2;
            p[n-2]=value_a();
            q[n-2]=value_b();
            A| one[1]
            B| two[1]
            _| one[2]
            p-=1;
            *p=*q;
            _| one[1]
            B| q[-1]
            _| two[3]
        """),
        'copied-field':main("""
            struct Pair x={0,0};
            x.a=value_a();
            x.b=value_b();
            struct Pair y=x;
            x.a=0;
            char **t=&y.b;
            *t=y.a;
            A| y.b
            B| x.b
            _| x.a
            y.a=0;
            _| y.a
            A| *t
            B| x.b
        """,pair),
    }
    cpp={
        'two-same-values':main("""
            char *a[3]={0,0,0};
            a[0]=value_a();
            a[1]=a[0];
            set_to(a[1],value_b());
            A| a[0]
            B| a[1]
            _| a[2]
            set_to(a[0],a[1]);
            set_to(a[1],nullptr);
            B| a[0]
            _| a[1]
            _| a[2]
        """,put),
        'forward-and-clear':main("""
            Pair u{},v{};
            through(u.a,value_a());
            through(v.a,value_b());
            A| u.a
            B| v.a
            _| u.b
            through(u.b,v.a);
            through(v.a,nullptr);
            A| u.a
            B| u.b
            _| v.a
            _| v.b
        """,pair+'\n'+put+'\nvoid through(char *&where,char *v){auto &w=where;set_to(w,v);}'),
        'value-vs-ref':main("""
            Pair h{};
            h.a=value_a();
            char *r=copy_to(h.a,value_b());
            A| h.a
            B| r
            _| h.b
            set_to(h.b,r);
            set_to(h.a,nullptr);
            _| h.a
            B| h.b
            B| r
        """,pair+'\n'+put+'\nchar *copy_to(char *x,char *v){ x=v; return x; }'),
        'nested-call':main("""
            Pair p{},q{};
            p.b=value_a();
            set_to(p.a,read_at(p.b));
            set_to(q.a,read_at(p.a));
            set_to(p.a,value_b());
            B| p.a
            A| p.b
            A| q.a
            _| q.b
            set_to(p.b,q.b);
            _| p.b
            A| q.a
        """,pair+'\n'+put+'\nchar *read_at(char *const &x){ return x; }'),
        'hold-before-repoint':main("""
            char *x=0,*y=0;
            char **cursor=&x;
            auto &same=*cursor;
            auto &also=same;
            cursor=&y;
            set_to(*cursor,value_b());
            set_to(also,value_a());
            A| x
            B| y
            A| same
            same=nullptr;
            _| x
            _| also
            B| *cursor
        """,put),
        'ref-with-offset':main("""
            char *a[5]={};
            int i=1;
            auto &x=a[i+1];
            auto &y=x;
            i=2;
            set_to(y,value_b());
            set_to(a[i+1],value_a());
            _| a[1]
            B| a[2]
            A| a[3]
            A| a[i+1]
            x=nullptr;
            _| a[2]
            A| a[3]
            _| y
        """,put),
        'repeat-member':main("""
            Pair p{},q{};
            set_to(p.a,value_a());
            set_to(q.a,value_b());
            swap_slots(p.a,q.a);
            B| p.a
            A| q.a
            _| p.b
            swap_slots(p.a,p.a);
            B| p.a
            A| q.a
            swap_slots(q.b,q.a);
            _| q.a
            A| q.b
            B| p.a
        """,pair+'\n'+put+'\nvoid swap_slots(char *&x,char *&y){char *tmp=x; x=y; y=tmp;}'),
        'two-calls-index':main("""
            char *xs[4]={};
            int j=1;
            set_to(xs[j++],value_b());
            char *s=read(xs[j++]);
            A| read_replace(s,value_a())
            B| xs[1]
            _| xs[2]
            _| xs[3]
            _| s
            set_to(xs[j],value_a());
            A| xs[3]
            _| xs[2]
        """,put+'\nchar *read(char *x){return x;}\nchar *read_replace(char *x,char *v){x=v; return x;}'),
        'child-field':main("""
            Outer u{},v{};
            set_to(u.p.a,value_b());
            set_to(v.p.b,value_a());
            auto &r=u.p.b;
            r=v.p.b;
            B| u.p.a
            A| u.p.b
            A| v.p.b
            _| v.p.a
            v.p.b=nullptr;
            A| r
            _| v.p.b
        """,pair+'\nstruct Outer{Pair p;};\n'+put),
        'copy-then-bind':main("""
            Pair u{};
            u.a=value_a();
            u.b=value_b();
            Pair v(u);
            auto &x=v.a;
            set_to(x,nullptr);
            _| v.a
            B| v.b
            A| u.a
            set_to(u.b,u.a);
            A| u.b
            B| v.b
            _| x
        """,pair+'\n'+put),
        'custom-copy':main("""
            Node x(value_a(),value_b());
            Node y(x);
            B| y.a
            A| y.b
            A| x.a
            B| x.b
            y.b=nullptr;
            _| y.b
            A| x.a
        ""","""struct Node {
            char *a,*b;
            Node(char *x,char *y):a(x),b(y){}
            Node(const Node &other):a(other.b),b(other.a){}
        };"""),
        'two-vectors':main("""
            std::vector<char*> xs(3), ys(3);
            set_to(xs.at(0),value_a());
            set_to(ys[0],value_b());
            set_to(xs[1],ys.at(0));
            A| xs[0]
            B| xs.at(1)
            _| ys[1]
            B| ys.at(0)
            set_to(ys.at(0),nullptr);
            _| ys[0]
            B| xs[1]
            A| xs.at(0)
        ""","#include <vector>\n"+put),
    }
    for lang in ('c','cpp'):
        for name,body in (common if lang=='c' else {**common,**cpp}).items():
            yield name+'-'+lang,unit(body,lang)
