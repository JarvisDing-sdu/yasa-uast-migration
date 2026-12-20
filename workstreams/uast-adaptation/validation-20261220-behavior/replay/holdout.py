"""Fresh source families fixed after be6, with source-label permutation controls.
A permutation is paired with its original, never counted as an independent family.
"""
from cases import main, unit
import re

def exchange(text):
    swap={'A|':'B|','B|':'A|','value_a(':'value_b(','value_b(':'value_a('}
    swapped=re.sub(r'A\||B\||value_[ab]\(',lambda x:swap[x[0]],text)
    assert swapped!=text
    return swapped

def holdout():
    pair='struct Pair { char *first; char *second; };'
    shared={
        'end-relative': main("""
            char *cells[5]={0,0,0,0,0};
            char **end=cells+5;
            int n=2;
            end[-n]=value_b();
            end[-1]=value_a();
            char **kept=&cells[n+1];
            A| cells[4]
            B| *kept
            _| cells[2]
            end-=n;
            end[-1]=*kept;
            *kept=0;
            _| cells[3]
            B| cells[2]
            A| end[1]
        """),
        'independent-records':main("""
            struct Pair x={value_a(),0}, y={0,value_b()};
            char **py=&y.second, **px=&x.second;
            *px=*py;
            *py=x.first;
            A| y.second
            _| y.first
            B| x.second
            char *old=exchange_cell(px,0);
            B| old
            _| x.second
            A| x.first
            A| *py
        """,pair+'\nchar *exchange_cell(char **cell,char *v){char *prior=*cell;*cell=v;return prior;}'),
        'offset-composition':main("""
            char *p[6]={0,0,0,0,0,0};
            int j=1;
            char **a=odd(p,j++);
            char **b=odd(p,j);
            *a=value_a();
            *b=value_b();
            A| p[3]
            B| p[5]
            _| p[4]
            swap_cells(a,b);
            B| p[3]
            A| p[5]
            _| p[1]
            swap_cells(a,a);
            B| *a
        """, """
            char **odd(char **p,int i){return &p[i*2+1];}
            void swap_cells(char **a,char **b){char *tmp=*a;*a=*b;*b=tmp;}
        """),
        'write-via-selected':main("""
            char *a[3]={0,value_a(),0}, *b[3]={0,value_b(),0};
            int pick=0;
            char **first=choose(pick,a,b);
            first[0]=first[1];
            _| a[0]
            B| b[0]
            A| a[1]
            pick=1;
            char **next=choose(pick,a,b);
            next[2]=next[1];
            first[1]=0;
            _| b[1]
            A| a[2]
            B| first[0]
            _| b[2]
        ""","char **choose(int select_first,char **left,char **right){return select_first?left:right;}"),
        'copy-versus-link':main("""
            struct Pair origin={value_b(),value_a()};
            struct Pair old=flip(origin);
            char **slot=&origin.first;
            A| old.first
            B| old.second
            *slot=0;
            _| origin.first
            A| origin.second
            B| old.second
            old.first=*slot;
            _| old.first
        """,pair+"""
            struct Pair flip(struct Pair p){
                char *tmp=p.first;
                p.first=p.second;
                p.second=tmp;
                return p;
            }
        """)
    }
    cpp={
        'borrow-versus-snapshot':main("""
            char *d[3]={value_a(),0,value_b()};
            char *const &alias=access_at(0,d);
            char *const &saved=copy_at(0,d);
            reset(access_at(0,d),d[2]);
            B| alias
            A| saved
            _| d[1]
            reset(access_at(0,d),nullptr);
            _| alias
            A| saved
            B| d[2]
        ""","""
            char *&access_at(int i,char **d){return d[i];}
            char *copy_at(int i,char **d){return d[i];}
            void reset(char *&p,char *v){p=v;}
        """),
        'two-checked-views':main("""
            std::vector<char*> a(3), b(3);
            int i=0;
            assign(a.at(i++),value_a());
            assign(b.operator[](i),value_b());
            auto &first=a[0];
            auto &second=b.at(1);
            A| first
            B| second
            _| b.at(0)
            first=second;
            second=nullptr;
            B| a.at(0)
            _| b[1]
            _| a[i]
        ""","#include <vector>\nvoid assign(char *&out,char *p){out=p;}"),
        'object-parameter-modes':main("""
            Pair a={value_a(),value_b()};
            Pair b=a;
            char *&r=b.first;
            overwrite(b,a);
            A| a.first
            B| a.second
            B| r
            _| b.second
            a.second=nullptr;
            B| b.first
            _| a.second
        """,pair+'\nvoid overwrite(Pair &dest,Pair src){dest.first=src.second;src.first=nullptr;dest.second=src.first;}'),
        'overload-selection':main("""
            char *a=value_a(), *b=value_b();
            Pick x(&a), y(b);
            A| x.ptr
            B| y.ptr
            a=nullptr;
            b=nullptr;
            _| a
            _| b
            A| x.ptr
            B| y.ptr
        ""","""
            struct Pick {
                char *ptr;
                explicit Pick(char **p):ptr(*p){}
                explicit Pick(char *p):ptr(p){}
            };
        """),
        'field-chain':main("""
            Pair x={nullptr,value_a()}, y={value_b(),nullptr};
            char **p=&x.first;
            char *&r=*p;
            char *&s=r;
            p=&y.first;
            put(s,*p);
            *p=nullptr;
            _| y.first
            A| x.second
            B| x.first
            B| s
            put(x.first,nullptr);
            _| r
            _| s
            A| x.second
        """,pair+'\nvoid put(char *&place,char *v){place=v;}'),
        'checked-array-view':main("""
            std::array<char*, 4> x={{nullptr,nullptr,nullptr,nullptr}};
            char *&cell=x.at(2);
            char *&neighbor=x[1];
            update(cell,value_a());
            update(neighbor,value_b());
            _| x[0]
            B| x.at(1)
            A| x[2]
            neighbor=cell;
            cell=nullptr;
            A| x[1]
            _| x.at(2)
            _| x[3]
        ""","#include <array>\nvoid update(char *&cell,char *v){cell=v;}")
    }
    for lang in ('c','cpp'):
        for name,text in (shared if lang=='c' else {**shared,**cpp}).items():
            mirrored=exchange(text)
            assert exchange(mirrored)==text
            yield name+'-'+lang,unit(text,lang)
            yield name+'-swapped-'+lang,unit(mirrored,lang)
