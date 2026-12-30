"""Integer-only reference vs pointer tests. Expected values are written before collecting YASA data."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'validation-20261220-behavior/replay'))
from integer_cases import emit

def probes():
    for lang in ('c','cpp'):
        cpp=lang=='cpp'
        address='' if cpp else '&'
        deref='' if cpp else '*'
        ref='&' if cpp else '*'
        put=f'void put(int {ref}slot, int n){{ {deref}slot=n; }}'
        for choice in (0,1):
            call=f'pick(flag,{address}a,{address}b)'
            yield emit(f'choose-{choice}',lang,f"""
                int a=37,b=37,flag={choice};
                int {ref}live={call};
                int saved={deref}live;
                {deref}{call}=51;
                {51 if choice else 37} | a
                {37 if choice else 51} | b
                51 | {deref}live
                37 | saved
                flag={1-choice};
                put({call},68);
                {51 if choice else 68} | a
                {68 if choice else 51} | b
                51 | {deref}live
                {deref}live=0;
                {0 if choice else 68} | a
                {68 if choice else 0} | b
            """,f'int {ref}pick(int flag,int {ref}x,int {ref}y){{return flag ? x : y;}}\n'+put)
        for kind,expr,form in (
            ('identity','p',ref),
            ('deref','*p' if cpp else 'p','*'),
            ('chain','forward(p)',ref),
        ):
            if not cpp and kind=='deref':continue
            helper=f'int {ref}forward(int {ref}p){{return p;}}\n' if kind=='chain' else ''
            arg='&' if form=='*' else ''
            yield emit('relay-'+kind,lang,f"""
                int x=19,y=23;
                int {ref}where=relay({arg}x);
                {deref}relay({arg}x)=77;
                77 | x
                77 | {deref}where
                put(relay({arg}y),{deref}where);
                77 | y
                {deref}where=62;
                62 | x
                77 | y
                int v[3]={{3,5,7}},i=0;
                {deref}relay({arg}v[i++])=39;
                put(relay({arg}v[i++]),28);
                2 | i
                39 | v[0]
                28 | v[1]
                7 | v[2]
            """,helper+f'int {ref}relay(int {form}p){{return {expr};}}\n'+put)
        for name,expr in (('subscript','p[i]'),('shift','p[1+i]'),('plus','*(p+i)')):
            shift=int(name=='shift')
            call='cell(data,i++)'
            yield emit('index-'+name,lang,f"""
                int data[4]={{21,30,45,77}},i=0;
                int {ref}old={call};
                {deref}{call}=81;
                put({call},{deref}old);
                3 | i
                21 | data[0]
                {30 if shift else 81} | data[1]
                {81 if shift else 21} | data[2]
                {30 if shift else 77} | data[3]
                {deref}old=16;
                16 | data[{shift}]
                {30 if shift else 21} | data[{shift+2}]
            """,f'int {ref}cell(int *p,int i){{return {address}({expr});}}\n'+put)
        for form,owner,arg in (('ref',ref,address),('ptr','*','&')):
            if not cpp and form=='ptr':continue
            op='.' if owner=='&' else '->'
            yield emit('record-'+form,lang,f"""
                struct Item a={{11,38}},b={{11,38}};
                int {ref}held=field({arg}a);
                {deref}field({arg}a)=13;
                13 | a.y
                11 | a.x
                13 | {deref}held
                put(field({arg}b),{deref}held);
                {deref}held=74;
                74 | a.y
                13 | b.y
                11 | b.x
            """,'struct Item { int x,y; };\n'+f'int {ref}field(struct Item {owner}obj){{return {address}obj{op}y;}}\n'+put)
    yield emit('const-alias','cpp',"""
        int x=7;
        const int &live=see(x);
        int copy=see(x);
        x=21;
        21 | live
        7 | copy
        21 | see(x)
        int n=0, a[2]={22,99};
        const int &again=see(a[n++]);
        a[0]=15;
        15 | again
        1 | n
    """,'const int &see(const int &p){return p;}')
    yield emit('snapshot-control','cpp',"""
        int x=7;
        const int &copy=take(x);
        x=21;
        7 | copy
        21 | take(x)
        int n=0, a[2]={22,99};
        const int &again=take(a[n++]);
        a[0]=15;
        22 | again
        1 | n
    """,'int take(const int &p){return p;}')
