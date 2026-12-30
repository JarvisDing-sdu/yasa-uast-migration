"""Independent controls for the mechanisms repaired after the six-project run."""
import os
import sys
from pathlib import Path

PRIOR = Path(__file__).resolve().parents[2] / 'validation-20261221-new-projects' / 'replay'
sys.path.insert(0, str(PRIOR))
from controls import render, native, digest, identifiers, obj, save


def extra():
    for lang in ('c', 'cpp'):
        prefix = lang + '-'
        record = 'typedef struct Pair { int first; int next; } Pair;'
        for form, target in [('arrow', 'p->next'), ('star', '(*p).next')]:
            yield prefix + 'fields-' + form, lang, [record, (
                'static int act(Pair *p) { ' + target + '=4; ' + target + '+=2; return ' + target + '++; }')], [
                'Pair r={11,5};', 'int old=act(&r);'], [('old', 6), ('r.next', 7), ('r.first', 11)]
        yield prefix + 'step-once', lang, [record,
            'static int act(Pair *p) { (p++)->next+=4; return p->next; }'], [
                'Pair r[2]={{11,5},{3,8}};', 'int seen=act(r);'], [
                ('r[0].next', 9), ('r[1].next', 8), ('seen', 8)]
        for count in [0, 1, 3, 8]:
            for kind, loop in [('up', 'for(int i=0;i<n;++i) total+=i;'),
                               ('down', 'while(n--) total+=n;')]:
                yield prefix + kind + str(count), lang, [
                    'static int sum(int n) { int total=7; '+loop+' return total; }'], [
                    f'int out=sum({count});'], [('out', 7 + count * (count-1)//2)]
        for kind, typ, expected in [('signed', 'int', -1), ('unsigned', 'unsigned', 1)]:
            result = 'n>100' if kind == 'unsigned' else 'n'
            yield prefix + 'last-test-' + kind, lang, [
                f'static int finish({typ} n) {{ while(n--) {{}} return {result}; }}'], [
                    'int zero=finish(0);', 'int more=finish(3);'], [('zero', expected), ('more', expected)]
        yield prefix + 'per-call', lang, [
            'static void add(int n, long *p){for(int i=0;i<n;i++) p[i]+=2;}'], [
            'long a[3]={10,11,12};', 'add(0,a);', 'add(2,a);', 'add(1,a);'], [
            ('a[0]',14), ('a[1]',13), ('a[2]',12)]
        yield prefix + 'alias', lang, [
            'typedef unsigned char Byte;',
            'static int pick(const unsigned char *p, int i){return *((const Byte *)(p+i));}'], [
            'unsigned char a[3]={17,43,18};', 'int b=pick(a,1);'], [('b',43)]
    methods = [
        'struct Trio { int x, y, z;',
        '  int &operator[](int i) { switch(i){case 2:return z; case 5:return x; default:break;} return y; }',
        '  int &pick(int i) { if(i==2) return y; return z; }',
        '  int copy(int i) const { if(i==2) return y; return z; }',
        '};']
    for index, selected in [(2,2), (5,0), (1,1)]:
        values = [3,3,3]
        values[selected] = 10
        yield 'cpp-return'+str(index),'cpp',methods,[
            'Trio obj{3,3,3};', f'int i={index};', 'int saved=obj.copy(2);', 'obj[i++]+=7;'], [
            ('i',index+1), ('saved',3), *zip(['obj.x','obj.y','obj.z'],values)]
    yield 'cpp-reference-alias','cpp',methods,[
        'Trio obj{4,4,4};', 'int &slot=obj[5];', 'slot=2;', 'obj.pick(2)=12;'], [
        ('obj.x',2), ('obj.y',12), ('obj.z',4), ('slot',2)]
    yield 'cpp-distinct-objects','cpp',methods,[
        'Trio a{2,4,6}, b{2,4,6};', 'int before=a[2];', 'a[2]=b[5];', 'b[2]=11;'], [
        ('before',6), ('a.z',2), ('b.z',11), ('b.x',2)]


def prepare(work):
    for name, lang, decl, body, probes in extra():
        directory = work/'extra'/name
        main = directory/('main.' + lang)
        source, points = render(lang, decl, body, probes)
        if (directory/'input.json').exists():
            assert main.read_text() == source and obj(directory/'input.json')['expected'] == points
            continue
        directory.mkdir(parents=True, exist_ok=True)
        main.write_text(source)
        args = [os.environ['CC' if lang == 'c' else 'CXX'], '-std=c11' if lang == 'c' else '-std=c++17']
        entry = dict(directory=str(directory), file=str(main), arguments=args+['-c', str(main)])
        save(directory/'compile_commands.json', [entry])
        save(directory/'profile.json', dict(version=1,profileId=name,units=[dict(entryId=identifiers(entry),domainId=name)]))
        save(directory/'rules.json', [dict(checkerIds=['taint_flow_c_cpp_input'],sources={},sinks={})])
        native(work, directory, lang, main, args, points)
        save(directory/'input.json',dict(name=name,lang=lang,source=digest(main),expected=points,read=probes))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('assertions are required')
    prepare(Path(sys.argv[1]).resolve())
