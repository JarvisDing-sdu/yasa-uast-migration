"""Held-out public GArray access macro. Only use actual arrays of the correct type and extent."""
library='glib/garray.h'
header='62ac3d19ee7bfdac23931dbb3c856d28575a35c77804f5d57e926454418bf943'
initial=[11,12,13,14,15,16]


def cases():
    yield 'store','int','g_array_index(&a,int,4)=71;', {4:71}
    yield 'load','int','data[1]=g_array_index(&a,int,3);', {1:14}
    yield 'narrow','short','g_array_index(&a,short,2)=73;', {2:73}
    yield 'last','int','g_array_index(&a,int,a.len-1)=74;', {5:74}
    yield 'increment','int','''int i=1;
    g_array_index(&a,int,i++)=75;
    data[4]=i;''', {1:75,4:2}
    yield 'window','int','''a.data=(gchar*)(data+1);
    a.len=5;
    g_array_index(&a,int,2)=76;''', {3:76}
    yield 'views','int','''GArray b;
    b.data=(gchar*)(data+2);
    b.len=4;
    g_array_index(&b,int,1)=77;
    data[1]=g_array_index(&a,int,3);
    g_array_index(&a,int,3)=78;
    data[5]=g_array_index(&b,int,1);''', {1:77,3:78,5:78}
    yield 'address','int','''int *p=&g_array_index(&a,int,2);
    *p=79;''', {2:79}
    yield 'read-only','int','''int x=g_array_index(&a,int,2);
    (void)x;''', {}
    yield 'direct','int','''(void)a;
    data[2]=81;''', {2:81}


def generate():
    for key,kind,operation,updates in cases():
        for lang in ('c','cpp'):
            src='#include <glib.h>\n'
            src+=('extern "C" ' if lang=='cpp' else '')+'void observe_integer(int,int);\n'
            src+='int main(void) {\n'
            src+='    '+kind+' data[6]={'+','.join(map(str,initial))+'};\n'
            src+='''    GArray a;
    a.data=(gchar*)data;
    a.len=6;
    '''+operation+'\n'
            expected=[]
            for i,v in enumerate(initial):
                expected.append([src.count('\n')+1,updates.get(i,v)])
                src+=f'    observe_integer(data[{i}],__LINE__);\n'
            yield f'g-{key}-{lang}',lang,src+'    return 0;\n}\n',expected
