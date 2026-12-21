"""A second level of control. argc 1..3 reaches every leaf in the nested cases."""
from conditions import Trial
from thresholds import Partition


def examples():
    for lang in ('c','cpp'):
        for key,outer,inner,values in [
            ('left', '< 3', '== 1', (10, 6, 11)),
            ('right', '== 1', '== 2', (11, 10, 6)),
        ]:
            sub = f'(argc {inner} ? (n+=3) : (n-=1))'
            a,b = (sub, '(n+=4)') if key=='left' else ('(n+=4)', sub)
            yield 'nested-'+key+'-'+lang, Partition(lang,
                f'int n=7;\nint value=argc {outer} ? {a} : {b};',
                ('n','value'), tuple((v,v) for v in values))
        yield 'nested-pass-'+lang, Partition(lang,
            'int n=5;\nint value=argc < 3 ? (argc == 2 ? (n+=1) : 17) : (n-=2);',
            ('n','value'), ((5,17),(6,6),(3,3)))
        yield 'nested-skip-'+lang, Partition(lang,
            'int n=7;\nint value=argc < 3 && (argc == 2 || (n+=3)) ? 2 : 8;',
            ('n','value'), ((10,2),(7,2),(7,8)))
        yield 'nested-forward-'+lang, Trial(lang,
            'int n=5;\nint value=argc == 1 || pass(&n) ? 17 : 19;',
            ('n','value'), ((5,17),(9,17)),
            'int add(int *p) { *p+=4; return 1; }\nint pass(int *q) { return add(q); }')
        yield 'overwrite-arm-'+lang, Trial(lang,
            'int n=2;\nint value=argc == 1 ? (n+=1,n+=7) : (n-=1,n+=4);',
            ('n','value'), ((10,10),(5,5)))
        yield 'post-merge-'+lang, Trial(lang,
            'int n=2;\nint first=argc == 1 ? (n+=1) : (n+=3);\nn=13;\n'
            'int last=argc == 1 ? (n+=4) : (n-=2);',
            ('first','last','n'), ((3,17,17),(5,11,11)))
