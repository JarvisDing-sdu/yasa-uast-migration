"""After freezing 91506996, vary expression structure and storage together."""
import operator
from conditions import Trial
from thresholds import Partition


def examples():
    for lang in ('c','cpp'):
        # Distinguish doing nothing, doing the write once, and doing it twice.
        # The observer reads i only after the previous full expression.
        for flag in (0,3):
            for label,op,run in [('and','&&',flag!=0),('or','||',flag==0)]:
                yield f'offset-{label}-{flag}-{lang}',Trial(lang,
                    f'int a[4]={{17,8,4,13}}, i=1, use={flag};\n'
                    f'int r=use {op} (a[i++] -= 3) ? 71 : 23;',
                    ('a[0]','a[1]','a[2]','a[3]','i','r'),
                    ((17,5 if run else 8,4,13,2 if run else 1,71 if flag or op=='||' else 23),))
        # Exercise each side of the byte boundary after two complete wraps.
        for n in (511,512,513):
            x=n%256
            yield f'double-wrap-{n}-{lang}',Trial(lang,
                f'int n={n}, y=11;\nint b=(unsigned char)n;\n'
                'int r=(b || (y-=7)) ? 37 : 41;\nint z=!b;',
                ('n','b','r','y','z'),((n,x,37,11 if x else 4,int(not x)),))
        # Preserve associations when operands are in a different order. Each
        # joint value maps to a unique integer in the three expressions below.
        for label,p,q,f,g in [
                ('apart','< 3','> 4',operator.lt,operator.gt),
                ('at','== 3','!= 4',operator.eq,operator.ne),
                ('within','<= 3','<= 4',operator.le,operator.le),
                ('tails','>= 3','< 4',operator.ge,operator.lt)]:
            samples=[]
            for argc in range(1,7):
                a=30 if f(argc,3) else 50
                b=3 if g(argc,4) else 7
                samples.append((a,b,b+a,a-b,b*a))
            yield f'ordered-{label}-{lang}',Partition(lang,
                f'int a=argc {p} ? 30 : 50;\nint b=argc {q} ? 3 : 7;\n'
                'int sum=b+a;\nint delta=a-b;\nint product=b*a;',
                ('a','b','sum','delta','product'),tuple(samples))
        for use in (0,1):
            yield f'pointer-{use}-{lang}',Trial(lang,
                f'int n=7, m=9, use={use};\nint r=inc(&m,use) || inc(&n,1) ? 43 : 47;',
                ('n','m','r'),((7 if use else 9,11,43),),
                'int inc(int *p,int v) { *p+=2; return v; }')
    for first,second in [(3,8),(8,3)]:
        mark='struct Mark { int *const log; int id; ~Mark() { *log = *log * 10 + id; } };'
        yield f'leave-same-{first}',Trial('cpp',
            'int log=1;\n{ Mark a{&log,'+str(first)+'}; Mark b{&log,'+str(second)+'}; }',
            ('log',),((100+second*10+first,),),mark)
        yield f'leave-inner-{first}',Trial('cpp',
            'int log=1, seen=0;\n{ Mark a{&log,'+str(first)+'};\n'
            '  { Mark b{&log,'+str(second)+'}; }\n  seen=log; }',
            ('seen','log'),((10+second,100+second*10+first),),mark)
    yield 'or-call',Trial('cpp',
        'int n=13;\nGate g{1};\nint r=g || increment(&n);',('n','r'),((15,23),),
        'struct Gate { int v; };\nint increment(int *p) { *p+=2; return 11; }\n'
        'int operator||(Gate g,int k){ return g.v ? 23 : k; }')
    yield 'or-builtin',Trial('cpp',
        'int n=13;\nint g=1;\nint r=g || increment(&n);',('n','r'),((13,1),),
        'int increment(int *p) { *p+=2; return 11; }')
