"""Can an uncertain array write keep both the original and the written value?"""
from conditions import Trial


def examples():
    for lang in ('c','cpp'):
        for key,expr in [('direct','argc > 1 ? 1 : 3'),('saved','i'),('pointer','i')]:
            init='int a[5]={11,12,13,14,15};\n'
            if key!='direct':init+='int i=argc > 1 ? 1 : 3;\n'
            if key=='pointer':init+='int *p=a+1;\n'
            init+=('p' if key=='pointer' else 'a')+'['+expr+']=49;'
            all_slots=tuple(f'a[{i}]' for i in range(5))
            if key=='pointer':
                runs=((11,12,13,14,49),(11,12,49,14,15))
            else:
                runs=((11,12,13,49,15),(11,49,13,14,15))
            yield 'store-'+key+'-'+lang,Trial(lang,init,all_slots,runs)
        for key,expr,runs in [
            ('single','1 : 1',((11,41,13,14),(11,41,13,14))),
            ('same','1 : 3',((11,12,13,41),(11,41,13,14))),
        ]:
            yield 'twice-'+key+'-'+lang,Trial(lang,
                'int a[4]={11,12,13,14};\nint i=argc > 1 ? '+expr+';\na[i]=32;\na[i]=41;',
                ('a[0]','a[1]','a[2]','a[3]'),runs)
        yield 'overwritten-'+lang,Trial(lang,
            'int a[4]={11,12,13,14};\nint i=argc > 1 ? 1 : 3;\na[i]=32;\na[1]=41;',
            ('a[0]','a[1]','a[2]','a[3]'),((11,41,13,32),(11,41,13,14)))
        yield 'readback-'+lang,Trial(lang,
            'int a[4]={11,12,13,14};\nint i=argc > 1 ? 1 : 3;\na[i]=32;',
            ('a[i]','a[1]','a[3]','a[2]'),((32,12,32,13),(32,32,14,13)))
        yield 'independent-'+lang,Trial(lang,
            'int a[4]={11,12,13,14};\nint i=argc > 1 ? 1 : 3;\nint j=argc > 1 ? 3 : 1;\na[i]=32;\na[j]=41;',
            ('a[0]','a[1]','a[2]','a[3]'),((11,41,13,32),(11,32,13,41)))
