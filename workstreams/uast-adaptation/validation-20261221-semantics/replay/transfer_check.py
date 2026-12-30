"""Same input transformation, two real implementations: GLib macros and Recast templates."""
from conditions import Trial


def examples():
    # Make a value cross the byte boundary before selecting between bounds.
    # Neither macro receives an argument that can be modified upon re-evaluation.
    for lang, header, include, smaller, larger in [
        ('c', 'glib', '#include <glib.h>', 'MIN', 'MAX'),
        ('cpp', 'recast', '#include "Recast.h"', 'rcMin', 'rcMax'),
    ]:
        for raw in (256, 259, 261, 265, 266):
            byte = raw % 256
            bounded = min(max(byte, 3), 9)
            yield f'cross-{raw}-{lang}', Trial(lang,
                f'int raw={raw}, low=3, high=9;\nint value=(unsigned char)raw;\n'
                f'int raised={larger}(value,low);\nint bounded={smaller}(raised,high);\n'
                'int n=2;\nint v=value && (n+=4) ? 11 : 17;',
                ('value','raised','bounded','n','v'),
                ((byte,max(byte,3),bounded,6 if byte else 2,11 if byte else 17),),include,header)
