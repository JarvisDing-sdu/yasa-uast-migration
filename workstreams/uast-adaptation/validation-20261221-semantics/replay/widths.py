"""The same narrowing conversion controls a branch as a literal and as a saved value."""
from conditions import Trial


def examples():
    for lang in ('c','cpp'):
        for tag,ctype,modulus in [('byte','unsigned char',256),('word','unsigned short',65536)]:
            for index in (0,1):
                num=modulus+index
                cast=f'({ctype}){num}'
                yield f'width-{tag}-{index}-{lang}', Trial(lang,
                    f'int n=7;\nint x={num};\nint a={cast} ? 13 : 11;\n'
                    f'int b=({ctype})x ? 13 : 11;\n'
                    f'int c={cast} && (n+=2) ? 17 : 19;\n'
                    f'int d=({cast} == 0) ? 23 : 29;',
                    ('a','b','c','d','n'), ((13,13,17,29,9) if index else (11,11,19,23,7),))
        yield 'width-order-'+lang, Trial(lang,
            'int x=257, n=0;\nint a=(unsigned char)(++n, x) ? 13 : 11;\n'
            'int b=(unsigned char)(++n, 256) ? 17 : 19;',
            ('n','a','b'), ((2,13,19),))
