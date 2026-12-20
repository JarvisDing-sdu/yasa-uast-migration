"""A bounded independent check of aliases and index evaluation.

Enumerate every order on four slots. Apply four transpositions in that order,
then invert the sequence. This tests both intermediate states and restoration.
"""
from itertools import permutations
from sequence_cases import program

start=(53,11,0,92)
def states(schedule):
    row=list(start)
    for direction,indices in [('f',range(4)),('r',reversed(range(4)))]:
        for i in indices:
            j=schedule[i]
            row[i],row[j]=row[j],row[i]
            for k,x in enumerate(row):yield direction+str(k),x
    assert row==list(start)

def permutations4():
    for order in permutations(range(4)):
        label=''.join(map(str,order))
        expected=list(states(order))
        for language in ('c','cpp'):
            if language=='c':
                helper='void trade(int *p,int *q){int next=*q;*q=*p;*p=next;}'
                call='trade(&values[i],&values[via[i]]);'
            else:
                helper='void trade(int &p,int &q){int next=q;q=p;p=next;}'
                call='trade(values[i],values[via[i]]);'
            yield program('perm-'+label,language,f"""
                int values[4]={{53,11,0,92}};
                int via[4]={{{','.join(map(str,order))}}};
                for (int i=0;i<4;++i){{
                    {call}
                    @f0 values[0]
                    @f1 values[1]
                    @f2 values[2]
                    @f3 values[3]
                }}
                for (int i=3;i>=0;--i){{
                    {call}
                    @r0 values[0]
                    @r1 values[1]
                    @r2 values[2]
                    @r3 values[3]
                }}
            """,expected,helper)
