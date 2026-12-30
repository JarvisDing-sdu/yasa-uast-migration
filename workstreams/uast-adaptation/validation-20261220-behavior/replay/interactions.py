"""Additional feature interactions. Each observation reads a live, initialized value."""
from cases import main,unit

def interactions():
    pair='struct Duo { char *first; char *second; };'
    put='void replace(char *&target, char *v) { target=v; }'
    common={
        'aggregate-pass':main("""
            struct Duo pair={0,0};
            pair.first=value_a();
            pair.second=value_b();
            char *r=pick(pair);
            B| r
            A| pair.first
            B| pair.second
            pair.first=0;
            _| pair.first
            B| r
        """,pair+'\nchar *pick(struct Duo d) { d.first=d.second; d.second=0; return d.first; }'),
        'aggregate-return':main("""
            struct Duo item={0,0};
            item.first=value_b();
            item.second=value_a();
            struct Duo reversed=flip(item);
            B| item.first
            A| item.second
            A| reversed.first
            B| reversed.second
            reversed.first=0;
            _| reversed.first
            A| item.second
        """,pair+'\nstruct Duo flip(struct Duo d) { char *v=d.first;d.first=d.second;d.second=v;return d; }'),
        'aggregate-assign':main("""
            struct Duo left={0,0},right={0,0};
            left.first=value_a();
            left.second=value_b();
            right=left;
            left.second=0;
            A| right.first
            B| right.second
            _| left.second
            right.first=0;
            _| right.first
            A| left.first
            B| right.second
        """,pair),
        'nested-offset':main("""
            char *items[6]={0,0,0,0,0,0};
            int i=1;
            items[(i+1)*2]=value_a();
            items[2*i+1]=value_b();
            _| items[2]
            B| items[3]
            A| items[4]
            char **p=&items[2*i+2];
            B| p[-1]
            *p=0;
            _| items[4]
            B| items[3]
        """),
        'through-end':main("""
            char *cells[4]={0,0,0,0};
            char **end=cells+4;
            int k=1;
            end[-k]=value_a();
            end[-2]=value_b();
            _| cells[1]
            B| cells[2]
            A| cells[3]
            char **copy=end;
            *--copy=0;
            _| cells[3]
            _| end[-1]
            B| end[-2]
        """),
        'computed-unsigned':main("""
            char *values[5]={0,0,0,0,0};
            unsigned i=1;
            values[i+1u]=value_a();
            values[i+2u]=value_b();
            _| values[1]
            A| values[2]
            B| values[3]
            char **p=&values[i+2u];
            A| p[-1]
            p[-1]=0;
            _| values[2]
            B| *p
        """),
        'ordinary-macro':main("""
            char *p[4]={0,0,0,0};
            int i=0;
            SLOT(p,i++)=value_b();
            SLOT(p,i++)=value_a();
            _| p[0]
            B| p[1]
            A| p[2]
            _| p[3]
            SLOT(p,0)=0;
            _| p[1]
            A| p[i]
        ""","#define SLOT(a,n) ((a)[(n)+1])"),
        'zero-offset-parameter':main("""
            char *slots[4]={0,0,0,0};
            char **at=slots+1;
            store(at,0,value_a());
            store(at,1,value_b());
            _| slots[0]
            A| slots[1]
            B| slots[2]
            store(at+1,-1,0);
            _| slots[1]
            B| slots[2]
        ""","void store(char **p,int n,char *v){ p[n]=v; }"),
    }
    cpp={
        'ref-by-const':main("""
            Duo p{};
            p.first=value_a();
            p.second=value_b();
            char *const &live=p.first;
            char *copy=live;
            p.first=p.second;
            B| live
            A| copy
            p.first=nullptr;
            _| live
            A| copy
            B| p.second
        """,pair),
        'ref-local-const':main("""
            char *x=value_a();
            char *const &live=x;
            auto snapshot=x;
            x=value_b();
            A| snapshot
            B| live
            x=nullptr;
            _| live
            A| snapshot
            _| x
        """),
        'ref-element-const':main("""
            char *p[3]={};
            p[1]=value_b();
            int k=1;
            char *const &live=p[k++];
            auto copy=live;
            p[1]=value_a();
            A| live
            B| copy
            _| p[k]
            p[1]=nullptr;
            _| live
            B| copy
        """),
        'ref-during-call':main("""
            char *v=value_a(), *q=value_b();
            char *r=exchange(v,v,q);
            B| r
            B| v
            A| exchange(v,v,value_a())
            A| v
            _| exchange(v,v,nullptr)
            _| v
        ""","char *exchange(char *&dst, char *const &read, char *x){ dst=x; return read; }"),
        'array-only-part':main("""
            char *slots[4]={};
            int i=1;
            char *&first=*(slots+i);
            first=value_a();
            replace(*(slots+i+1),value_b());
            A| slots[1]
            B| slots[2]
            _| slots[0]
            first=nullptr;
            _| slots[1]
            B| slots[2]
        """,put),
        'read-temporary':main("""
            char *v=value_b();
            char *const &tmp=copy_of(v);
            v=value_a();
            B| tmp
            A| v
            v=nullptr;
            B| tmp
            _| v
        ""","char *copy_of(char *x){return x;}"),
        'copy-store-forward':main("""
            Duo one{};
            one.first=value_b();
            one.second=value_a();
            Duo two=one;
            replace(two.second,two.first);
            replace(two.first,nullptr);
            B| one.first
            A| one.second
            _| two.first
            B| two.second
        """,pair+'\n'+put),
        'address-of-reference':main("""
            Duo x{}, y{};
            x.first=value_a();
            y.first=value_b();
            auto &r=x.first;
            char **addr=&r;
            *addr=y.first;
            B| x.first
            B| r
            _| x.second
            x.first=value_a();
            A| *addr
            B| y.first
            replace(r,nullptr);
            _| *addr
        """,pair+'\n'+put),
        'forward-slot':main("""
            char *a[4]={};
            int n=1;
            replace(slot(a,n++),value_a());
            char *&bound=slot(a,n++);
            bound=value_b();
            _| a[0]
            A| a[1]
            B| a[2]
            _| a[3]
            replace(bound,a[1]);
            A| a[2]
            _| a[n]
        """,put+'\nchar *&slot(char **items,int i){ return items[i]; }'),
        'self-and-peer':main("""
            Duo x{},y{};
            replace(x.first,value_a());
            replace(y.second,value_b());
            assign_and_clear(x.first,y.second);
            B| x.first
            _| y.second
            replace(y.second,value_a());
            assign_and_clear(x.first,x.first);
            _| x.first
            A| y.second
        """,pair+'\n'+put+'\nvoid assign_and_clear(char *&x,char *&y){x=y;y=nullptr;}'),
    }
    for lang in ('c','cpp'):
        for name,body in (common if lang=='c' else {**common,**cpp}).items():
            yield name+'-'+lang,unit(body,lang)
