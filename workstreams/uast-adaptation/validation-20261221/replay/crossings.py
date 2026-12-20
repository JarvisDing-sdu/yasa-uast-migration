"""Extra programs beyond the first development set. Explicitly include non-proofs."""
from planes import initial

# The last four checks are *limits*. They count towards overall mismatch, including
# any stale read, even if the analyzer correctly refrains from guessing a slot.
limits = ('byte-count', 'different-unit', 'narrow-cast', 'narrow-copy')


def cases():
    yield 'postfix', 'c', '', '''int index=2;
    *(int*)((char*)data+sizeof(int)*index++)=42;
    data[0]=index;''', {0:3,2:42}
    yield 'load', 'c', '', '''data[1]=*(int*)((unsigned char*)data+sizeof(*data)*4);''', {1:15}
    yield 'same-values', 'cpp', '', '''int *l=data+3;
    int *r=reinterpret_cast<int*>(reinterpret_cast<char*>(l)-2*sizeof(int));
    *r=42;
    *l=42;
    *r=47;''', {1:47,3:42}
    yield 'same-size-alias', 'c', '', '''unsigned long width=sizeof(int);
    unsigned long stride=width*2;
    *(int*)((char*)data+stride+width)=68;
    *(int*)((char*)data+width)=48;''', {1:48,3:68}
    yield 'roundtrip', 'c', '', '''char *last=(char*)data+sizeof(int)*6;
    *(int*)(last-sizeof(int))=37;''', {5:37}
    yield 'direct-result', 'cpp', 'int &entry(char *p,int n){ return *(int*)(p+n); }', \
        'entry((char*)data,3*sizeof(int))=71;', {3:71}
    yield 'direct-unit', 'cpp', 'int &entry(unsigned char *p,int i){ return *reinterpret_cast<int*>(p+sizeof(int)*i); }', \
        'entry((unsigned char*)data,3)=72;', {3:72}
    yield 'local-unit', 'cpp', '''int &entry(unsigned char *p,int i) {
    unsigned char *r = p + i*sizeof(int);
    int *q = reinterpret_cast<int*>(r);
    return *q;
}''', 'entry((unsigned char*)data,2)=73;', {2:73}
    yield 'signed-step', 'cpp', '''int &entry(unsigned char *p,int step,int i) {
    unsigned char *r = p + i*step;
    int *q = reinterpret_cast<int*>(r);
    return *q;
}''', 'entry((unsigned char*)(data+4),sizeof(*data),-3)=74;', {1:74}
    yield 'inline-copy', 'cpp', '', '''int *src=(int*)((char*)data+sizeof(int)*3);
    int *dst=(int*)((char*)data+sizeof(int)*5);
    *dst=*src;''', {5:14}
    # On the measured target int=4 bytes, short=2 bytes, unsigned char=8 bits.
    # A generic analyzer should not assume any of these values.
    yield 'byte-count', 'c', '', '*(int*)((char*)data+8)=52;', {2:52}
    yield 'different-unit', 'c', '', '*(int*)((char*)data+4*sizeof(short))=54;', {2:54}
    yield 'narrow-cast', 'c', '', '''int bytes=(unsigned char)(sizeof(int)*65);
    *(int*)((char*)data+bytes)=56;''', {1:56}
    yield 'narrow-copy', 'cpp', '', '''unsigned long total=sizeof(int)*65;
    unsigned char truncated=total;
    int bytes=truncated;
    *(int*)((char*)data+bytes)=58;
    data[0]=data[65];
    *(int*)((char*)data+total)=60;''', {0:76,1:58,65:60}


def generate():
    for name,lang,helper,action,changes in cases():
        src = ('extern "C" ' if lang=='cpp' else '') + 'void observe_integer(int,int);\n'
        src += helper + '\nint main(void) {\n'
        large=name.startswith('narrow-')
        extent=68 if large else 6
        indices=[0,1,2,64,65,66] if large else range(extent)
        values=[11+i for i in range(extent)]
        src += f'    int data[{extent}]={{'+','.join(map(str,values))+'};\n    '+action+'\n'
        expected=[]
        for i in indices:
            expected.append([src.count('\n')+1,changes.get(i,values[i])])
            src+=f'    observe_integer(data[{i}],__LINE__);\n'
        yield name, lang, src + '    return 0;\n}\n', expected
