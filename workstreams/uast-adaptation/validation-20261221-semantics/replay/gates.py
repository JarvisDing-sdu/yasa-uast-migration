"""Follow-up probes for stored logical values, stores on unknown paths and nested guards."""
from conditions import Trial
from thresholds import Partition


def examples():
    for lang in ('c','cpp'):
        for flag in (0, 1):
            yield f'saved-{flag}-{lang}', Trial(lang,
                f'int flag={flag}, y=2;\nint a=!flag;\nint b=flag && (y+=3);\n'
                'int c=flag || (y-=2);\nint n=7;\nif (flag) n=17;',
                ('a','b','c','y','n'), ((0,1,1,5,17) if flag else (1,0,0,0,7),))
            yield f'skip-rhs-{flag}-{lang}', Trial(lang,
                f'int flag={flag}, n=2;\nint v=(!flag || (n+=3)) && flag ? 19 : 7;',
                ('flag','n','v'), ((flag,5,19) if flag else (flag,2,7),))
            yield f'index-{flag}-{lang}', Trial(lang,
                f'int flag={flag}, a[3]={{3,5,7}}, i=0;\nint v=flag && (a[i++] += 3) ? 7 : 8;',
                ('a[0]','a[1]','a[2]','i','v'), ((6,5,7,1,7) if flag else (3,5,7,0,8),))
        yield 'optional-both-' + lang, Trial(lang,
            'int n=5;\nint v=argc < 2 ? (n+=3) : (n-=2);',
            ('n','v'), ((8,8),(3,3)))
        yield 'optional-call-' + lang, Trial(lang,
            'int n=7;\nint v=argc > 1 && update(&n) ? 11 : 13;',
            ('n','v'), ((7,13),(10,11)),
            'int update(int *n) { *n+=3; return 1; }')
        yield 'optional-array-' + lang, Trial(lang,
            'int a[3]={2,3,5};\nint v=argc > 1 || (a[1] += 5) ? 17 : 13;',
            ('a[0]','a[1]','a[2]','v'), ((2,8,5,17),(2,3,5,17)))
        yield 'joint-minus-' + lang, Partition(lang,
            'int a=argc <= 3 ? 4 : 8;\nint b=argc < 4 ? 1 : 5;\nint d=a-b, p=a*b;',
            ('a','b','d','p'), ((4,1,3,4),)*3 + ((8,5,3,40),)*2)
    yield 'overloaded-and-cpp', Trial('cpp',
        'int n=7;\nFlag f{0};\nint v=f && tick(&n);', ('n','v'), ((10,13),),
        'struct Flag { int value; };\nint tick(int *n){ *n+=3; return 13; }\n'
        'int operator&&(Flag f,int x){ return f.value ? 11 : x; }')

