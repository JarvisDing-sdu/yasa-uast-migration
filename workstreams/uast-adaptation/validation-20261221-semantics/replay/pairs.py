"""One observation identifies each pair, so two correct marginals are insufficient."""
from thresholds import Partition

# The first component occupies tens and the second occupies units. All
# thresholds are inside 1..6 with a point on both sides of each boundary.
TABLE = (
    ('equal',       '< 3',  '< 3',  (11,11,22,22,22,22)),
    ('complement',  '< 3',  '>= 3', (12,12,21,21,21,21)),
    ('overlap',     '< 4',  '< 2',  (11,12,12,22,22,22)),
    ('disjoint',    '== 2', '== 4', (22,12,22,21,22,22)),
    ('boundary',    '> 2',  '>= 2', (22,21,11,11,11,11)),
    ('nested',      '!= 3', '<= 4', (11,11,21,11,12,12)),
)


def examples():
    for lang in ('c', 'cpp'):
        for key, first, second, pairs in TABLE:
            yield f'joint-{key}-{lang}', Partition(lang,
                f'int x=argc {first} ? 10 : 20;\nint y=argc {second} ? 1 : 2;\n'
                f'int z=argc {first} ? 1 : 2;\nint pair=x+y;\nint same=y==z ? 7 : 9;',
                ('x', 'y', 'pair', 'same'), tuple((p//10*10,p%10,p,7 if p//10==p%10 else 9) for p in pairs))

