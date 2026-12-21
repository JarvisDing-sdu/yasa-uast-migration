"""Extra inputs for a missed threshold, plus comparisons with independently checked relations."""
import operator
from conditions import Trial
import guards

class Partition(Trial):
    def build(self):
        # Retain the original source lines without rewriting an earlier frozen generator.
        src,sites=replace_base(self).build()
        assert all(len(row)==len(sites) for row in self.runs)
        return src,[[line,sorted({row[i] for row in self.runs})] for i,(line,_) in enumerate(sites)]


def replace_base(case):
    return Trial(case.lang,case.body,case.outputs,case.runs[:2],case.definitions,case.header)


def examples():
    for name,original in guards.examples():
        if name.startswith('unrelated-'):
            one,two=original.runs
            # argc in 1..6 covers both thresholds and at least one value above 4.
            more=(one,two,two,two,(11,31,13,42),(11,31,13,42))
            yield name,Partition(original.lang,original.body,original.outputs,more)
    ops={'<':operator.lt, '>':operator.gt, '==':operator.eq, '!=':operator.ne, '<=':operator.le, '>=':operator.ge}
    for lang in ('c','cpp'):
        for key,lhs,low,rhs,high in [
            ('same-threshold','<',3,'>=',3), ('equal','==',3,'!=',3),
            ('inside','>=',2,'<=',4), ('separate','<',2,'>',4),
            ('different','!=',2,'!=',4), ('strict','>=',3,'>',3),
        ]:
            rows=[]
            for argc in range(1,7):
                values=[11,12,13,14]
                values[1 if ops[lhs](argc,low) else 3]=31
                values[3 if ops[rhs](argc,high) else 1]=42
                rows.append(tuple(values))
            yield 'threshold-'+key+'-'+lang,Partition(lang,
                f'int a[4]={{11,12,13,14}};\nint i=argc {lhs} {low} ? 1 : 3;\n'
                f'int j=argc {rhs} {high} ? 3 : 1;\na[i]=31;\na[j]=42;',
                ('a[0]','a[1]','a[2]','a[3]'),tuple(rows))
