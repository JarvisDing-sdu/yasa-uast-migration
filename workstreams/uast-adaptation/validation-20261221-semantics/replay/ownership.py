"""Separate storage selection from values that happen to be equal."""
from conditions import Trial


def examples():
    for pick in ('first', 'second'):
        decl = ('first' if pick == 'first' else 'second')
        yield 'owner-' + pick, Trial('cpp',
            'Counter a{2}, b{2};\nBox box{&a,&b};\nbox.update();',
            ('a.n','b.n'), ((5,2) if pick == 'first' else (2,5),),
            'struct Counter { int n; void add() { n+=3; } };\n'
            f'struct Box {{ Counter *first, *second; void update() {{ {decl}->add(); }} }};')
    yield 'owner-nested', Trial('cpp',
        'Box a{{7},13};\na.c.add();', ('a.c.n','a.n'), ((10,13),),
        'struct Counter { int n; void add() { n+=3; } };\nstruct Box { Counter c; int n; };')
    yield 'constant-types', Trial('cpp',
        'int a=get<First>(), b=get<Second>();\nint n=41;',
        ('a','b','n','First::n','Second::n'), ((7,13,41,7,13),),
        'struct First { static constexpr int n=7; };\n'
        'struct Second { static constexpr int n=13; };\n'
        'template<class T> int get() { return T::n; }')
    yield 'constant-shadow', Trial('cpp',
        'A a{11};\nint n=41;',
        ('a.n','B::n','n'), ((11,7,41),),
        'struct A { int n; };\nstruct B { static const int n=7; };')
    yield 'array-template', Trial('cpp',
        'int a[3]={2,3,5};\nint& x=slot(a,1);\nx=11;\nslot(a,2)+=8;',
        ('a[0]','a[1]','a[2]','x'), ((2,11,13,11),),
        'template<class T> T& slot(T *a,int n){ return a[n]; }')
    yield 'forward-template', Trial('cpp',
        'int n=17;\nint& x=alias(n);\nx=39;', ('n','x'), ((39,39),),
        'template<class T> T& identity(T& x){ return x; }\n'
        'template<class T> T& alias(T& v){ return identity(v); }')
    yield 'reference-vs-temporary', Trial('cpp',
        'int n=2;\nconst int& a=alias(n);\nconst int& b=copy(n);\nn=31;',
        ('n','a','b'), ((31,31,2),),
        'template<class T> T& alias(T& x){ return x; }\n'
        'template<class T> T copy(T x){ return x; }')
    for shape, member, init in [('ptr','int *const p;', '&n'), ('enum','int *p; const Mode kind;', '&n, Mode::run')]:
        yield 'guard-' + shape, Trial('cpp',
            'int n=7, during=0;\n{ Guard g{' + init + '}; during=n; }',
            ('during','n'), ((7,12),),
            'enum class Mode { run };\nstruct Guard { '+member+' ~Guard(){ *p+=5; } };')

