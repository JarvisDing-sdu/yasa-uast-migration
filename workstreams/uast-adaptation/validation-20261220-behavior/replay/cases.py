"""Hand-written functional examples. A/B/_ are the two object identities and null.
The marker lines in this specification are removed before parsing or execution.
All observations are unconditional, each should run exactly once in source order.
"""
from textwrap import dedent

def unit(body, lang):
    """Generate the same source bytes for the real compilers and the analyzer."""
    decl='char *value_a(void); char *value_b(void); void observe_value(const char *, int);'
    lines=[decl if lang=='c' else 'extern "C" { '+decl+' }']
    sites={}
    for line in dedent(body).strip().splitlines():
        stripped=line.strip()
        if len(stripped)>2 and stripped[0] in 'AB_' and stripped[1:3]=='| ':
            sites[len(lines)+1]=stripped[0]
            line='    observe_value('+stripped[3:]+', __LINE__);'
        lines.append(line)
    assert set(sites.values())==set('AB_')
    return '\n'.join(lines)+'\n',sites

def main(body, extra=''):
    return extra+'\nint main(void) {\n'+dedent(body)+'    return 0;\n}\n'

def development():
    common={
        'calibration':main("""
            char *x=value_a(), *y=value_b(), *z=0;
            A| x
            B| y
            _| z
            z=x;
            x=y;
            y=0;
            B| x
            _| y
            A| z
        """),
        'pointer-steps':main("""
            char *a[5] = {0, 0, 0, 0, 0};
            char **p=&a[1], **saved=p;
            *p++=value_a();
            *p=value_b();
            A| *saved
            B| p[0]
            A| p[-1]
            _| p[1]
            p+=-1;
            B| p[1]
            *p=0;
            _| *saved
            B| a[2]
            _| a[3]
        """),
        'returned-pointer':main("""
            char *a[4]={0, 0, 0, 0};
            char **x=locate(a,1), **y=locate(a,2);
            *x=value_a();
            *y=value_b();
            A| a[1]
            B| a[2]
            _| a[0]
            A| *(y-1)
            *locate(a,1)=0;
            _| *x
            B| *y
            _| a[3]
        ""","static char **locate(char **p,int n){return p+n;}"),
        'member-address':main("""
            struct Pair s={0,0}, other={0,0};
            char **q=&s.left;
            put(q,value_a());
            put(&s.right,value_b());
            A| s.left
            B| s.right
            _| other.left
            q=&other.left;
            put(q,s.right);
            put(&s.right,0);
            B| *q
            _| s.right
            A| s.left
            _| other.right
        ""","struct Pair { char *left, *right; };\nstatic void put(char **out, char *v){ *out=v; }"),
        'copy-aggregate':main("""
            struct Pair src={0,0};
            src.left=value_a();
            src.right=value_b();
            struct Pair dest=src;
            dest.left=dest.right;
            dest.right=0;
            A| src.left
            B| src.right
            B| dest.left
            _| dest.right
            src.right=0;
            B| dest.left
            _| src.right
            A| src.left
        ""","struct Pair { char *left, *right; };"),
        'index-arithmetic':main("""
            char *a[5]={0,0,0,0,0};
            int i=1;
            a[i+1]=value_a();
            a[i++]=value_b();
            B| a[1]
            A| a[2]
            _| a[3]
            A| a[i]
            char **tail=a+4;
            B| tail[1-4]
            A| tail[-2]
            tail[0-2]=0;
            _| a[2]
            B| a[i-1]
        """),
        'short-loop-copy':main("""
            char *src[3]={0,0,0}, *dst[3]={0,0,0};
            src[0]=value_b();
            src[1]=value_a();
            char **p=src, **q=dst;
            for (int i=0;i<2;++i) *q++=*p++;
            B| dst[0]
            A| dst[1]
            _| dst[2]
            _| *p
            B| src[0]
            *(q-1)=0;
            A| src[1]
            _| dst[1]
            B| dst[0]
        """),
        'array-member':main("""
            struct Row row={{0,0,0}};
            char **q=row.cells+1;
            q[-1]=value_a();
            *q=value_b();
            A| row.cells[0]
            B| row.cells[1]
            _| row.cells[2]
            row.cells[0]=*q;
            B| q[-1]
            q[0]=0;
            _| row.cells[1]
            B| row.cells[0]
        ""","struct Row { char *cells[3]; };"),
    }
    put='void put(char *&x, char *v) { x=v; }'
    span='struct Span { char **p; char *&get(int i) const { return p[i+1]; } };'
    cpp={
        'ref-variable':main("""
            char *x=value_a(), *y=value_b();
            char *&alias=x;
            auto& next=alias;
            auto snapshot=next;
            A| next
            B| y
            next=y;
            B| x
            B| alias
            A| snapshot
            x=nullptr;
            _| alias
            _| next
            A| snapshot
        """),
        'ref-field':main("""
            Pair x{}, y{};
            x.left=value_a();
            x.right=value_b();
            auto& alias=x.left;
            auto old=alias;
            alias=x.right;
            B| x.left
            B| alias
            A| old
            _| y.left
            put(alias,nullptr);
            _| x.left
            B| x.right
            _| alias
        """,'struct Pair { char *left, *right; };\n'+put),
        'ref-dereference':main("""
            char *a[4]={};
            char **p=a+1;
            char *&alias=*p++;
            alias=value_a();
            *p=value_b();
            A| a[1]
            B| a[2]
            _| a[0]
            put(alias,a[2]);
            B| a[1]
            *p=nullptr;
            B| alias
            _| a[2]
        """,put),
        'ref-element-chain':main("""
            char *a[3]={};
            int i=0;
            char *&one=a[i++];
            char *&two=one;
            put(two,value_a());
            a[i]=value_b();
            A| a[0]
            B| a[1]
            _| a[2]
            two=nullptr;
            _| a[0]
            _| one
            B| a[1]
        """,put),
        'arg-element':main("""
            char *a[4]={};
            int i=0;
            put(a[i++],value_a());
            put(a[i++],value_b());
            A| a[0]
            B| a[1]
            _| a[2]
            _| a[3]
            put(a[0],nullptr);
            _| a[0]
            B| a[1]
            a[i]=value_a();
            A| a[2]
            _| a[3]
        """,put),
        'arg-field':main("""
            Pair a{}, b{};
            put(a.left,value_a());
            put(b.left,value_b());
            A| a.left
            B| b.left
            _| a.right
            put(a.right,b.left);
            put(b.left,nullptr);
            B| a.right
            _| b.left
            A| a.left
            _| b.right
        """,'struct Pair { char *left, *right; };\n'+put),
        'arg-dereference':main("""
            char *a[4]={};
            char **p=a+1;
            put(*p++,value_a());
            put(*p,value_b());
            A| a[1]
            B| a[2]
            _| a[0]
            _| a[3]
            put(*(p-1),nullptr);
            _| a[1]
            B| *p
        """,put),
        'arg-accessor':main("""
            char *buf[4]={};
            Span s{buf};
            int i=0;
            put(s.get(i++),value_a());
            put(s.get(i),value_b());
            _| buf[0]
            A| buf[1]
            B| buf[2]
            _| buf[3]
            put(s.get(0),nullptr);
            _| s.get(0)
            B| s.get(1)
        """,span+'\n'+put),
        'two-arguments':main("""
            char *a[3]={};
            a[0]=value_a();
            a[1]=value_b();
            exchange(a[1],a[0]);
            B| a[0]
            A| a[1]
            _| a[2]
            exchange(a[1],a[2]);
            B| a[0]
            _| a[1]
            A| a[2]
        ""","void exchange(char *&x, char *&y) { char *t=x; x=y; y=t; }"),
        'rebind-view':main("""
            char *a[4]={}, *b[4]={};
            Span view{a};
            auto& r=view.get(0);
            view.p=b;
            view.get(0)=value_b();
            r=value_a();
            A| a[1]
            B| b[1]
            _| a[2]
            auto copy=r;
            a[1]=nullptr;
            _| r
            A| copy
            B| view.get(0)
        """,span),
        'vector-args':main("""
            std::vector<char*> v(3);
            put(v[0],value_b());
            put(v.at(1),value_a());
            B| v.at(0)
            A| v[1]
            _| v[2]
            auto& first=v[0];
            put(first,nullptr);
            _| v[0]
            A| v.at(1)
        ""","#include <vector>\n"+put),
        'vector-objects':main("""
            std::vector<char*> x(2), y(2);
            x[0]=value_a(); y[0]=value_b();
            auto &w=x.at(0);
            w=y.at(0);
            B| x[0]
            B| y[0]
            _| x[1]
            y[0]=value_a();
            A| y[0]
            B| w
            _| y[1]
        ""","#include <vector>"),
    }
    for lang in ('c','cpp'):
        for name,body in (common if lang=='c' else {**common,**cpp}).items():
            yield name+'-'+lang,unit(body,lang)

