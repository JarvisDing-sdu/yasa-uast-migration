"""Original, finite cross-translation-unit builds. No third-party program is executed."""
from textwrap import dedent

header="""#ifndef OFFSET
#error missing_configuration
#endif
#ifdef __cplusplus
extern "C" {
#endif
char *value_a(void);
char *value_b(void);
void observe_value(const char *, int);
#ifdef __cplusplus
}
#endif
"""
def unit(body):
    return '#include "api.h"\n'+dedent(body).strip()+'\n'

def observe(body):
    lines=[]
    for s in unit(body).splitlines():
        if s.startswith('    @ '):
            s='    observe_value('+s.strip()[2:]+', __LINE__);'
        lines.append(s)
    return '\n'.join(lines)+'\n'

def builds():
    declarations=header+"""#ifdef __cplusplus
extern "C" {
#endif
char **where(char **, int);
void write_at(char **, int, char *);
#ifdef __cplusplus
}
#endif
"""
    driver=observe("""
        int main(void) {
            char *cells[4]={0,0,0,0};
            write_at(cells,0,value_a());
            write_at(cells,1,value_b());
            @ cells[0]
            @ cells[1]
            @ cells[2]
            @ *where(cells,0)
            @ *where(cells,1)
            char **saved=where(cells,1);
            write_at(cells,0,*saved);
            *saved=0;
            @ *where(cells,0)
            @ *where(cells,1)
            @ cells[0]
            @ cells[1]
            @ cells[2]
        }
    """)
    locate=unit("char **where(char **base,int n) { return &base[n+OFFSET]; }")
    store=unit("void write_at(char **base,int n,char *x) { *where(base,n)=x; }")
    for name,a,b,c in [('all-c','c','c','c'),('all-cpp','cpp','cpp','cpp'),
                        ('cpp-c-cpp','cpp','c','cpp'),('c-cpp-c','c','cpp','c')]:
        yield name,{'api.h':declarations,'main.'+a:driver,'where.'+b:locate,'write.'+c:store},('AB_ABB_B__','_ABABB__B_')
    yield 'field-refs',{
        'api.h':header+'struct Box { char *a, *b; };\nvoid write_pair(Box &);\nvoid change(char *&,char *);\n',
        'set.cpp':unit("void change(char *&x,char *v){ x=v; }"),
        'route.cpp':unit("""
            void write_pair(Box &dest) {
            #if OFFSET
                change(dest.a,value_b());
                change(dest.b,value_a());
            #else
                change(dest.a,value_a());
                change(dest.b,value_b());
            #endif
            }
        """),
        'main.cpp':observe("""
            int main() {
                Box first{},second{};
                write_pair(first);
                @ first.a
                @ first.b
                @ second.b
                auto &r=first.b;
                change(second.a,r);
                change(r,nullptr);
                @ first.b
                @ second.a
                @ first.a
            }
        """),
    },('AB__BA','BA__AB')
    yield 'ref-result',{
        'api.h':header+'char *&select_at(char **,int);\nvoid fill(char *&,char *);\n',
        'select.cpp':unit("""
            char *&select_at(char **data, int i) {
            #if OFFSET
                return data[i+1];
            #else
                return data[i];
            #endif
            }
        """),
        'set.cpp':unit('void fill(char *&target,char *v){ target=v; }'),
        'main.cpp':observe("""
            int main() {
                char *a[4]={};
                int n=0;
                fill(select_at(a,n++),value_a());
                auto &ref=select_at(a,n++);
                ref=value_b();
                @ a[0]
                @ a[1]
                @ a[2]
                @ ref
                @ a[3]
                fill(ref,nullptr);
                @ select_at(a,0)
                @ select_at(a,1)
            }
        """),
    },('AB_B_A_','_ABB_A_')
    yield 'aggregate-path',{
        'api.h':header+'struct Data { char *x, *y; };\nData make_pair();\nData mix(Data);\n',
        'make.cpp':unit("""
            Data make_pair() {
                Data d{};
                d.x=value_a();
                d.y=value_b();
                return d;
            }
        """),
        'mix.cpp':unit("""
            Data mix(Data d) {
            #if OFFSET
                auto old=d.x; d.x=d.y; d.y=old;
            #endif
                return d;
            }
        """),
        'main.cpp':observe("""
            int main() {
                Data first=make_pair();
                Data second=mix(first);
                @ first.x
                @ first.y
                @ second.x
                @ second.y
                first.x=nullptr;
                second.y=nullptr;
                @ first.x
                @ first.y
                @ second.x
                @ second.y
            }
        """),
    },('ABAB_BA_','ABBA_BB_')
    yield 'callback-c',{
        'api.h':header+"""typedef void (*store_func)(char **,char *);
void place(char **,store_func);
void change(char **,char *);
""",
        'set.c':unit('void change(char **to,char *v){ *to=v; }'),
        'route.c':unit("""
            void place(char **elements, store_func store) {
                store(&elements[OFFSET],value_b());
                store(&elements[OFFSET+1],value_a());
            }
        """),
        'main.c':observe("""
            int main(void) {
                char *items[3]={0,0,0};
                place(items,change);
                @ items[0]
                @ items[1]
                @ items[2]
                change(&items[1],0);
                @ items[0]
                @ items[1]
                @ items[2]
            }
        """),
    },('BA_B__','_BA__A')
