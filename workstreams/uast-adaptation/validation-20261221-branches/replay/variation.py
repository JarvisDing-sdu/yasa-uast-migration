"""Seeded follow-up controls. Exercise different array sizes, predicates and reads."""
import operator
from random import Random

from thresholds import Partition

SEED = 20261221
OPS = {'<':operator.lt, '>':operator.gt, '==':operator.eq, '!=':operator.ne,
       '<=':operator.le, '>=':operator.ge}


def examples():
    rng = Random(SEED)
    for k, first in enumerate(OPS):
        second = rng.choice(list(OPS))
        # Always include a position common to both writes. Other cells
        # provide negative controls. Both conditions see the same input.
        size = rng.randrange(4, 8)
        p, q, r = rng.sample(range(size),3)
        left = (p, q)
        right = ((p, q), (r, p), (q, r))[k%3]
        low, high = rng.sample((2,3,4,5),2)
        start = rng.sample(range(11,39), size)
        one, two = rng.sample(range(50,92),2)
        body = ('int a['+str(size)+']={'+','.join(map(str,start))+'};\n'
                f'int i=argc {first} {low} ? {left[0]} : {left[1]};\n'
                f'int j=argc {second} {high} ? {right[0]} : {right[1]};\n'
                f'a[i]={one};\na[j]={two};')
        sites = tuple(f'a[{n}]' for n in range(size))+('a[i]','a[j]')
        runs=[]
        for n in range(1,7):
            i = left[0] if OPS[first](n,low) else left[1]
            j = right[0] if OPS[second](n,high) else right[1]
            cells=start.copy()
            cells[i]=one
            cells[j]=two
            runs.append((*cells,cells[i],cells[j]))
        for lang in ('c','cpp'):
            yield f'variation-{k}-{lang}', Partition(lang,body,sites,tuple(runs))
