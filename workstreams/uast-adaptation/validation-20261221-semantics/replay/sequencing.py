"""Observable effects of built-in short-circuit and conditional expressions."""
from conditions import Trial


def examples():
    for lang in ('c', 'cpp'):
        for bit in (0, 1):
            start = f'int flag={bit}, n=2, out=71;'
            for name, op, take in [('and', '&&', bit == 1), ('or', '||', bit == 0)]:
                yield f'local-{name}-{bit}-{lang}', Trial(lang,
                    start + f'\nint v=(flag {op} (n += 3)) ? 17 : 29;',
                    ('flag', 'n', 'v', 'out'), ((bit, 5 if take else 2,
                        17 if (bit or op == '||') else 29, 71),))
                yield f'compare-{name}-{bit}-{lang}', Trial(lang,
                    start + f'\nif (flag > 0 {op} (n += 3) == 5) out=23;',
                    ('n', 'out', 'flag'), ((5 if take else 2, 23 if (bit or op == '||') else 71, bit),))
            yield f'not-{bit}-{lang}', Trial(lang,
                start + '\nif (!flag) n += 3; else out=31;',
                ('n', 'out', 'flag'), ((2 if bit else 5, 31 if bit else 71, bit),))
            yield f'choice-{bit}-{lang}', Trial(lang,
                start + '\nint v=flag ? (n += 3) : (out -= 5);',
                ('n', 'out', 'v'), ((5, 71, 5) if bit else (2, 66, 66),))
            yield f'nested-{bit}-{lang}', Trial(lang,
                start + '\nint v=((flag && (n += 3)) || (out -= 5)) ? 19 : 37;',
                ('n', 'out', 'v'), ((5, 71, 19) if bit else (2, 66, 19),))
            yield f'calls-{bit}-{lang}', Trial(lang,
                start + '\nint v=(tick(&n, flag) && tick(&out, 1)) ? 19 : 37;',
                ('n', 'out', 'v'), ((3, 72, 19) if bit else (3, 71, 37),),
                'int tick(int *p, int result) { *p += 1; return result; }')
        yield 'optional-and-' + lang, Trial(lang,
            'int n=2;\nint v=(argc > 1 && (n += 3)) ? 17 : 29;',
            ('n', 'v'), ((2, 29), (5, 17)))
        yield 'optional-or-' + lang, Trial(lang,
            'int n=2;\nint v=(argc > 1 || (n -= 2)) ? 17 : 29;',
            ('n', 'v'), ((0, 29), (2, 17)))
        yield 'optional-choice-' + lang, Trial(lang,
            'int n=2, out=71;\nint v=argc > 1 ? (n += 3) : (out -= 5);',
            ('n', 'out', 'v'), ((2, 66, 66), (5, 71, 5)))

