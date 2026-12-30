"""Controls for complementary choices. Distinguish the predicate, not just the set of offsets."""
from conditions import Trial


def examples():
    for lang in ('c','cpp'):
        for label,other,targets in [
            ('parallel','argc > 1 ? 1 : 3',((11,12,13,42),(11,42,13,14))),
            ('reverse','argc > 1 ? 3 : 1',((11,42,13,31),(11,31,13,42))),
            ('overlap','argc > 1 ? 2 : 1',((11,42,13,31),(11,31,42,14))),
        ]:
            yield 'two-'+label+'-'+lang, Trial(lang,
                'int a[4]={11,12,13,14};\nint i=argc > 1 ? 1 : 3;\n'
                f'int j={other};\na[i]=31;\na[j]=42;',
                ('a[0]','a[1]','a[2]','a[3]'),targets)
        yield 'separate-arrays-'+lang,Trial(lang,
            'int a[4]={11,12,13,14};\nint b[4]={21,22,23,24};\n'
            'int i=argc > 1 ? 1 : 3;\na[i]=31; b[i]=42;',
            ('a[1]','a[3]','b[1]','b[3]','a[i]','b[i]'),((12,31,22,42,31,42),(31,14,42,24,31,42)))
        yield 'read-each-'+lang,Trial(lang,
            'int a[4]={11,12,13,14};\nint i=argc > 1 ? 1 : 3;\nint j=argc > 1 ? 3 : 1;\n'
            'a[i]=31;\na[j]=42;',
            ('a[i]','a[j]','a[1]','a[3]'),((31,42,42,31),(31,42,31,42)))
        yield 'unrelated-'+lang,Trial(lang,
            'int a[4]={11,12,13,14};\nint i=argc > 1 ? 1 : 3;\n'
            'int j=argc > 4 ? 3 : 1;\na[i]=31;\na[j]=42;',
            ('a[0]','a[1]','a[2]','a[3]'),((11,42,13,31),(11,42,13,14)))
        yield 'mutable-'+lang,Trial(lang,
            'int a[4]={11,12,13,14};\nint i=argc > 1 ? 1 : 3;\n'
            'argc=1;\nint j=argc > 1 ? 3 : 1;\na[i]=31;\na[j]=42;',
            ('a[0]','a[1]','a[2]','a[3]'),((11,42,13,31),(11,42,13,14)))
        yield 'reset-'+lang,Trial(lang,
            'int a[4]={11,12,13,14};\nint i=argc > 1 ? 1 : 3;\n'
            'int j=argc > 1 ? 3 : 1;\na[i]=31;\na[3]=63;\na[j]=42;',
            ('a[0]','a[1]','a[2]','a[3]'),((11,42,13,63),(11,31,13,42)))
