"""Post-freeze examples of adding const, including aliasing and boundaries. No project headers."""
initial=[11,12,13,14,15,16]


def cases():
    yield 'cast','int','data[0]=*((const Word*)data+2);',{0:13}
    yield 'local','unsigned int','''const Word *p=data;
    data[2]=83;
    data[1]=*(p+2);''',{1:83,2:83}
    yield 'copy','int','''Word *p=data+2;
    const Word *read=p;
    *p=84;
    data[0]=*(read+0);''',{0:84,2:84}
    yield 'past','long','''const Word *end=data+6;
    data[0]=*(end-1);''',{0:16}
    yield 'index','int','''Word *p=data+3;
    const Word *view=p;
    data[1]=view[-1];''',{1:13}
    yield 'eager','unsigned int','''int i=2;
    data[1]=*((const Word*)data+i++);
    data[3]=i;''',{1:13,3:3}
    yield 'nested','int','''const Word *p=data+1;
    const Word *q=p+2;
    data[4]=*(q-1);
    data[5]=*(p+0);''',{4:13,5:12}
    yield 'control','unsigned long','''const Word *p=data;
    Word copy=*(p+3);
    copy++;
    (void)copy;''',{}


def generate():
    for name,kind,body,changes in cases():
        for lang in ('c','cpp'):
            src=('extern "C" ' if lang=='cpp' else '')+'void observe_integer(int,int);\n'
            src+=f'typedef {kind} Word;\nint main(void) {{\n    Word data[6]={{'+','.join(map(str,initial))+'};\n'
            src+='    '+body+'\n'
            expected=[]
            for i,start in enumerate(initial):
                expected.append([1+src.count('\n'),changes.get(i,start)])
                src+=f'    observe_integer(data[{i}],__LINE__);\n'
            yield f'qual-{name}-{lang}',lang,src+'    return 0;\n}\n',expected
