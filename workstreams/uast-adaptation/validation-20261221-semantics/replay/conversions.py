"""Multiple conversions in a single scope must not share a mutable result key."""
from conditions import Trial


def examples():
    for lang in ('c','cpp'):
        for i, (a,b) in enumerate(((257,259),(259,257))):
            yield f'bytes-{i}-{lang}', Trial(lang,
                f'int a={a}, b={b};\nunsigned char x=a;\nunsigned char y=b;\n'
                'int lo=x, hi=y;',
                ('a','b','lo','hi','x','y'), ((a,b,a%256,b%256,a%256,b%256),))
            yield f'casts-{i}-{lang}', Trial(lang,
                f'int a={a}, b={b};\nint x=(unsigned char)a;\nint y=(unsigned char)b;\n'
                'x+=3;', ('x','y','a','b'), ((a%256+3,b%256,a,b),))
    for i,(a,b) in enumerate(((0,7),(7,0))):
        yield f'booleans-{i}', Trial('cpp',
            f'int a={a}, b={b};\nbool left=a, right=b;\nint x=left, y=right;\n'
            'int l=left ? 17 : 11, r=right ? 17 : 11;',
            ('x','y','l','r'), ((int(bool(a)),int(bool(b)),17 if a else 11,17 if b else 11),))

