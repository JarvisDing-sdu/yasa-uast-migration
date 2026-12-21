"""Small arithmetic/control programs. Expected values are fixed before running YASA."""
from dataclasses import dataclass

HEADERS = {
    'glib': ('glib/gmacros.h','bfe14a66b3b886008a9a082468872b412f2bd0ea0b2a9c1514ba503d075a783e'),
    'recast': ('Recast/Include/Recast.h','dea734c3ae3b0f436c7734ea2c911e2f5d9e333243d541204b9181d054cf90d2'),
}

@dataclass(frozen=True)
class Trial:
    lang: str
    body: str
    outputs: tuple
    runs: tuple
    definitions: str = ''
    header: str = ''

    def build(self):
        prefix = 'extern "C" ' if self.lang=='cpp' else ''
        lines = ([self.definitions] if self.definitions else []) + [prefix+'void observe_integer(int,int);']
        if len(self.runs)>1:
            lines += ['int main(int argc, char **argv) {','    (void)argv;']
        else:
            lines += ['int main(void) {']
        lines += ['    '+s for s in self.body.splitlines()]
        locations = []
        for expr in self.outputs:
            locations.append(sum(s.count('\n')+1 for s in lines)+1)
            lines.append('    observe_integer('+expr+', __LINE__);')
        assert len(self.runs) in (1,2) and all(len(row)==len(locations) for row in self.runs)
        expected = [[line,sorted({row[i] for row in self.runs})] for i,line in enumerate(locations)]
        return '\n'.join(lines+['    return 0;','}','']),expected


def examples():
    for lang in ('c','cpp'):
        for x,tag in [(-2,'low'),(3,'in'),(9,'high')]:
            # Both outcomes of each comparison occur, including the nested one.
            yield 'bounds-'+tag+'-'+lang,Trial(lang,
                f'int x={x}, low=1, high=5;\n'
                'int slot=x < low ? low : (x > high ? high : x);\n'
                'int a[6]={11,12,13,14,15,16};\n'
                'a[slot]=41;',
                ('slot','a[1]','a[3]','a[5]','a[0]'),
                ({-2:(1,41,14,16,11),3:(3,12,41,16,11),9:(5,12,14,41,11)}[x],))
            header = 'glib' if lang=='c' else 'recast'
            fn = 'CLAMP' if lang=='c' else 'rcClamp'
            include = '#include <glib.h>' if lang=='c' else '#include "Recast.h"'
            yield header+'-'+tag,Trial(lang,
                f'int x={x}, low=1, high=5;\nint slot={fn}(x, low, high);\n'
                'int a[6]={11,12,13,14,15,16};\na[slot]=42;',
                ('slot','a[1]','a[3]','a[5]','a[0]'),
                ({-2:(1,42,14,16,11),3:(3,12,42,16,11),9:(5,12,14,42,11)}[x],),include,header)
        for n in (2,3,4):
            yield 'operators-'+str(n)+'-'+lang,Trial(lang,f'int x={n}, edge=3;',
                tuple('x '+op+' edge ? 41 : 53' for op in ('<','<=','==','!=','>=','>')),
                ({2:(41,41,53,41,53,53),3:(53,41,41,53,41,53),4:(53,53,53,41,41,41)}[n],))
        for n in (2,3):
            yield 'if-'+str(n)+'-'+lang,Trial(lang,
                f'int n={n}, value=17;\nif (n < 3) value=27; else value=38;',
                ('value','n'),((27 if n==2 else 38,n),))
        yield 'unknown-'+lang,Trial(lang,'int n=argc;',
            ('n < 2 ? 41 : 53','n == 2 ? 42 : 57','n != 2 ? 19 : 19'),
            ((41,57,19),(53,42,19)))
        yield 'joined-'+lang,Trial(lang,'int n=argc > 1 ? 3 : 7;',
            ('n','n < 5 ? 32 : 61','n == 3 ? 13 : 16'),((7,61,16),(3,32,13)))
        yield 'stable-'+lang,Trial(lang,'int n=argc > 1 ? 3 : 4;',
            ('n','n < 5 ? 48 : 61','n == 3 ? 13 : 16'),((4,48,16),(3,48,13)))
