"""Separate aggregate name lookup from small signed arithmetic with controls."""
from conditions import Trial


def examples():
    for lang in ('c','cpp'):
        for label,member in [('other','target'),('same','x')]:
            # The field and the variable being initialized have distinct storage.
            yield f'field-{label}-{lang}',Trial(lang,
                'int x=17;\nstruct Pair p={11,x};\nx=23;',
                (f'p.{member}','p.copy','x'),((11,17,23),),
                'struct Pair { int '+member+'; int copy; };')
            yield f'address-{label}-{lang}',Trial(lang,
                'int x=17, y=7;\nstruct Slot p={&x};\n*p.'+member+'=23;',
                ('x','y','*p.'+member),((23,7,23),),
                'struct Slot { int *'+member+'; };')
            yield f'inner-{label}-{lang}',Trial(lang,
                'int x=17;\nstruct Box p={11,{&x}};\n*p.slot.'+member+'=23;',
                ('p.x','x','*p.slot.'+member),((11,23,23),),
                'struct Slot { int *'+member+'; };\nstruct Box { int x; struct Slot slot; };')
        for k in (1,7):
            yield f'linear-{k}-{lang}',Trial(lang,
                f'int x={k}, y=4;\nint *p=&x;\n*p=*p*10+y;\ny=6;',
                ('x','*p','y'),((k*10+4,k*10+4,6),))
        yield 'increment-'+lang,Trial(lang,
            'int x=4;\nint y=x++ * 7 - 3;',('x','y'),((5,25),))
    for label,member in [('other','target'),('same','x')]:
        for mark in ('set','linear'):
            code=f'*{member} = '+('id' if mark=='set' else f'*{member} * 10 + id')
            yield f'exit-{label}-{mark}', Trial('cpp',
                'int x=2, during=0;\n{ Mark item{&x,6}; during=x; }',
                ('during','x'),((2,6 if mark=='set' else 26),),
                'struct Mark { int *const '+member+'; int id; ~Mark() { '+code+'; } };')
