"""Operand and range controls. Keep the observed order and all six cells."""
from planes import initial
field='struct Cursor { int pos; };'


def cases():
    yield 'later-read',field,'''struct Cursor c={21};
    data[0]=c.pos++;
    data[1]=c.pos;
    data[2]=--c.pos;
    data[3]=c.pos;''',{0:21,1:22,2:21,3:21}
    yield 'left-once',field,'''struct Cursor a[2]={{18},{25}};
    int i=0;
    data[0]=a[i++].pos--;
    data[1]=i;
    data[2]=a[0].pos;
    data[3]=a[1].pos;''',{0:18,1:1,2:17,3:25}
    yield 'field-index',field,'''struct Cursor c={3};
    data[c.pos++]=27;
    data[c.pos]=28;
    data[0]=c.pos;''',{0:4,3:27,4:28}
    yield 'wide-before-cut','','''unsigned long n=65539;
    unsigned char b=n;
    unsigned short s=n;
    data[0]=b;
    data[1]=s;
    data[2]=n;''',{0:3,1:3,2:65539}
    yield 'wide-offset','','''unsigned n=65544;
    unsigned short delta=n;
    *(int*)((char*)data+delta)=31;
    data[3]=delta;''',{2:31,3:8}
    yield 'lossless','','''unsigned short s[3]={127U,32801U,65535U};
    data[0]=s[0];
    data[1]=s[1];
    data[2]=s[2];''',{0:127,1:32801,2:65535}
    yield 'two-field-types','''typedef unsigned char Pixel;
struct First { Pixel *p; };
struct Second { unsigned short *p; };''','''struct First a={0};
    struct Second b={0};
    unsigned short other[3]={17,18,19};
    a.p=(unsigned char*)data;
    b.p=other;
    *(int*)(a.p+sizeof(int))=41;
    *(b.p+1)=42;
    data[3]=other[0];
    data[4]=other[1];''',{1:41,3:17,4:42}


def generate():
    for lang in ('c','cpp'):
        for name,decl,action,changes in cases():
            text = ('extern "C" ' if lang=='cpp' else '')+'void observe_integer(int,int);\n'
            text += decl+'\nint main(void) {\n    int data[6]={11,12,13,14,15,16};\n    '+action+'\n'
            expected=[]
            for i,x in enumerate(initial):
                expected.append([text.count('\n')+1,changes.get(i,x)])
                text+=f'    observe_integer(data[{i}],__LINE__);\n'
            yield name+'-'+lang, lang, text+'    return 0;\n}\n', expected
