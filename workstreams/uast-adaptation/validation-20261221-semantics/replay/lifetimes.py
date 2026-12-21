"""C++17 value, identity, construction and scope exit. No uninitialized reads."""
from conditions import Trial

RECAST = '#include "Recast.h"'
CLOCK = RECAST + """
// Same out-of-line empty definition as Recast/Source/Recast.cpp, lines 81-84.
void rcContext::doResetLog() {}
struct Clock final : rcContext {
    int start, stop;
    explicit Clock(bool enabled) : rcContext(enabled), start(2), stop(5) {}
    void doStartTimer(rcTimerLabel) override { start += 3; }
    void doStopTimer(rcTimerLabel) override { stop += 7; }
};"""


def examples():
    for alias in (False, True):
        a, b = ('a[0]', 'a[0]' if alias else 'a[1]')
        yield ('recast-swap-alias' if alias else 'recast-swap'), Trial('cpp',
            f'int a[3]={{2,8,13}};\nrcSwap({a},{b});',
            ('a[0]', 'a[1]', 'a[2]'), ((2, 8, 13) if alias else (8, 2, 13),), RECAST, 'recast')
        ref = '&' if alias else ''
        yield ('lambda-ref' if alias else 'lambda-value'), Trial('cpp',
            f'int n=2;\nauto step=[{ref}n]() mutable {{ n += 3; return n; }};\n'
            'int first=step();\nint second=step();', ('n', 'first', 'second'),
            ((8 if alias else 2, 5, 8),))
        yield ('forward-ref' if alias else 'forward-copy'), Trial('cpp',
            f'int n=2;\nint {ref}x=element(n);\nx+=3;',
            ('n', 'x'), ((5 if alias else 2, 5),),
            'template<class T> T& element(T& x) { return x; }')
    for use in (False, True):
        flag = str(use).lower()
        yield 'recast-timer-' + flag, Trial('cpp',
            f'Clock clock({flag});\nint during=0;\n{{ rcScopedTimer timer(&clock, RC_TIMER_TEMP); '
            'during=clock.start; }', ('during', 'clock.start', 'clock.stop'),
            ((5, 5, 12) if use else (2, 2, 5),), CLOCK, 'recast')
        yield 'virtual-' + flag, Trial('cpp',
            ('Derived' if use else 'Base') + ' obj;\nBase& view=obj;\nint v=view.get();',
            ('v',), ((37 if use else 11,),),
            'struct Base { virtual int get() { return 11; } };\n'
            'struct Derived final : Base { int get() override { return 37; } };')
        yield 'destructor-' + flag, Trial('cpp',
            'int n=3, during=0;\n{ Guard obj(&n); during=n; }\nint after=n;',
            ('during', 'after'), ((6, 13 if use else 6),),
            'struct Guard { int *p; explicit Guard(int *v):p(v){ *p += 3; }\n'
            '    ~Guard() { ' + ('*p += 7;' if use else '') + ' } };')
    yield 'base-init', Trial('cpp', 'Child obj(17);\nobj.other=35;', ('obj.n', 'obj.other'), ((17, 35),),
        'struct Base { int n; explicit Base(int x):n(x){} };\n'
        'struct Child:Base { int other; explicit Child(int n):Base(n),other(31){} };')
    yield 'delegating-init', Trial('cpp', 'Cell a;\nCell b(23);', ('a.n', 'b.n'), ((17, 23),),
        'struct Cell { int n; Cell():Cell(17){} explicit Cell(int x):n(x){} };')
    yield 'dependent-init', Trial('cpp', 'Cell a=make<Cell>(17);', ('a.n',), ((17,),),
        'struct Cell { int n; explicit Cell(int x):n(x){} };\n'
        'template<class T> T make(int x) { return T(x); }')
    yield 'dependent-member', Trial('cpp', 'Cell a{17};\nint v=read(a);', ('v', 'a.n'), ((17, 17),),
        'struct Cell { int n; };\ntemplate<class T> int read(const T& x) { return x.n; }')
    yield 'dependent-name', Trial('cpp', 'int v=read<Cell>();', ('v',), ((17,),),
        'struct Cell { static constexpr int n=17; };\ntemplate<class T> int read() { return T::n; }')
    yield 'heap-cell', Trial('cpp', 'int *p=new int(11);\nint old=*p;\n*p=19;\nint now=*p;\ndelete p;',
        ('old', 'now'), ((11, 19),))
    yield 'heap-array', Trial('cpp', 'int *p=new int[3]{11,13,17};\np[1]=29;\n'
        'int a=p[0], b=p[1], c=p[2];\ndelete[] p;', ('a', 'b', 'c'), ((11, 29, 17),))
    yield 'pseudo-destructor', Trial('cpp',
        'int n=3;\nint observed=0;\nfinish(&n, &observed);',
        ('observed',), ((3,),),
        'template<class T> void finish(T *p,int *record) { *record=*p; p->~T(); }')

