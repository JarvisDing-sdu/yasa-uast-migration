"""After freezing 7fd1e344, change only a field name within each pair of programs."""
from conditions import Trial

# Explicitly fixed before calling YASA. Values stay within signed 16-bit range.
CASES = (('score', 5, 9, 3), ('sum', 8, 2, 9), ('cursor', 1, 5, 6), ('count', 3, 7, 2))


def examples():
    for index,(var,initial,base,factor) in enumerate(CASES):
        for label,key in [('distinct','field'),('same',var)]:
            for lang in ('c','cpp'):
                value=initial*factor+base
                yield f'row-{index}-{label}-{lang}',Trial(lang,
                    f'int {var}={initial};\nstruct Row row={{{base}, &{var}}};\n'
                    f'*row.dest = *row.dest * {factor} + row.{key};',
                    (var, 'row.'+key, '*row.dest'),((value,base,value),),
                    'struct Row { int '+key+'; int *dest; };')
            # Two objects share one address. Reversing the nested lifetimes
            # changes the digits even when an unordered list of writes matches.
            one=initial*factor+base
            two=one*factor+base+1
            yield f'nested-exit-{index}-{label}',Trial('cpp',
                f'int {var}={initial}, checkpoint=0;\n'
                '{ Step first{&'+var+','+str(base+1)+'};\n'
                '  { Step last{&'+var+','+str(base)+'}; }\n'
                '  checkpoint='+var+'; }',
                ('checkpoint',var),((one,two),),
                'struct Step { int *const '+key+'; int k;\n'
                '  ~Step() { *'+key+' = *'+key+' * '+str(factor)+' + k; } };')
