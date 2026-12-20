"""Reduced forms of address/member and byte-index expressions. No external APIs."""
from planes import initial

record = 'struct R { int n; char *pos; };'
view = 'typedef unsigned char Octet;\nstruct R { int n; Octet *pos; };'


def cases():
    yield 'direct-field',record,'v.n=39; data[4]=(&v)->n;', {4:39}
    yield 'write-field',record,'(&v)->n=38; data[4]=v.n;', {4:38}
    yield 'address-step',record,'''v.pos=(char*)data;
    v.n=3*sizeof(int);
    ((int*)((&v)->pos+(&v)->n))[1]=47;''',{4:47}
    yield 'byte-name',view,'''v.pos=(unsigned char*)data;
    *(int*)(v.pos+sizeof(int)*3)=55;''',{3:55}
    yield 'byte-reverse',view,'''v.pos=(unsigned char*)data;
    *(int*)(2*sizeof(int)+v.pos)=56;''',{2:56}
    yield 'sequenced',view,'''v.pos=(unsigned char*)data;
    v.n=5;
    *(int*)(v.n++,v.pos+2*sizeof(int))=58;
    data[5]=v.n;''',{2:58,5:6}
    yield 'change-base',view,'''v.pos=(unsigned char*)data;
    *(int*)(v.pos+sizeof(int))=61;
    v.pos=(unsigned char*)(data+2);
    *(int*)(v.pos+sizeof(int))=62;''',{1:61,3:62}
    yield 'two-objects',view,'''struct R w={0,0};
    v.pos=(unsigned char*)data;
    w.pos=(unsigned char*)(data+1);
    *(int*)(w.pos+2*sizeof(int))=64;
    *(int*)(v.pos+2*sizeof(int))=63;''',{2:63,3:64}
    yield 'scalar-copy',record,'''v.n=13;
    int saved=(&v)->n;
    v.n=67;
    data[4]=saved;''',{4:13}
    yield 'same-value',view,'''v.pos=(unsigned char*)data;
    *(int*)(v.pos+sizeof(int))=12;''',{}


def generate():
    for lang in ('c','cpp'):
        for name,decl,action,changes in cases():
            text = ('extern "C" ' if lang=='cpp' else '')+'void observe_integer(int,int);\n'
            text += decl+'\nint main(void) {\n    int data[6]={11,12,13,14,15,16};\n'
            text += '    struct R v={0,0};\n    '+action+'\n'
            expected=[]
            for i,x in enumerate(initial):
                expected.append([text.count('\n')+1,changes.get(i,x)])
                text+=f'    observe_integer(data[{i}],__LINE__);\n'
            yield name+'-'+lang, lang, text+'    return 0;\n}\n', expected
