"""Reduction without a third-party header. Use unrelated names and signedness controls."""
initial=[11,12,13,14,15,16]


def cases():
    yield 'subscript', 'unsigned int', '''struct Window w;
    w.size=6;
    data[w.size-1]=38;''', {5:38}
    yield 'read', 'unsigned long', '''Index n=5;
    data[0]=data[n-2];''', {0:14}
    yield 'saved', 'unsigned long', '''Index n=2;
    Index j=n*2;
    data[j+1]=39;''', {5:39}
    yield 'post', 'unsigned int', '''struct Window w;
    w.size=4;
    data[w.size++]=40;
    data[0]=(int)w.size;''', {0:5,4:40}
    yield 'back', 'long', '''Index n=1;
    int *last=data+5;
    last[n-3]=41;''', {3:41}
    yield 'bytes', 'unsigned long', '''Index n=3;
    unsigned char *start=(unsigned char*)data;
    int *p=(int*)(start+n*sizeof(data[0]));
    *p=42;''', {3:42}
    yield 'separate', 'unsigned int', '''Index n=5;
    data[n-1]=43;
    {
        typedef long Index;
        Index n=1;
        int *p=data+2;
        p[n-2]=44;
    }
    data[n]=45;''', {1:44,4:43,5:45}
    yield 'control', 'unsigned int', '''Index n=5;
    int x=data[n-1];
    (void)x;''', {}


def generate():
    for key,kind,action,updates in cases():
        for lang in ('c','cpp'):
            src=('extern "C" ' if lang=='cpp' else '')+'void observe_integer(int,int);\n'
            src+='typedef '+kind+' Count;\n'
            src+=('using Index=Count;' if lang=='cpp' else 'typedef Count Index;')+'\n'
            src+='struct Window { Index size; };\n'
            src+='int main(void) {\n'
            src+='    int data[6]={'+','.join(map(str,initial))+'};\n    '+action+'\n'
            expected=[]
            for i,v in enumerate(initial):
                expected.append([src.count('\n')+1,updates.get(i,v)])
                src+=f'    observe_integer(data[{i}],__LINE__);\n'
            yield f'idx-{key}-{lang}',lang,src+'    return 0;\n}\n',expected
