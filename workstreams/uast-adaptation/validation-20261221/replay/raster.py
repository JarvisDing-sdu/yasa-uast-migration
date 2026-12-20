"""Additional transfer panel, after R12 was frozen. Exercise the actual 32-bit Leptonica access macros."""
library='leptonica/src/arrayaccess.h'
header='3d0c332e2e98ed2d8472a8f45a221a6bf9e75ed0c25f471d8afaf15a5a94017f'
initial=[11,12,13,14,15,16]


def cases():
    yield 'direct','data[2]=51;', {2:51}
    yield 'fixed','SET_DATA_FOUR_BYTES(data,3,52);',{3:52}
    yield 'final','''l_uint32 n=6;
    SET_DATA_FOUR_BYTES(data,n-1,53);''',{5:53}
    yield 'saved','''l_uint32 k=2;
    l_uint32 offset=k+k;
    SET_DATA_FOUR_BYTES(data,offset+1,54);''',{5:54}
    yield 'index','''l_uint32 i=1;
    SET_DATA_FOUR_BYTES(data,i++,55);
    data[3]=i;''',{1:55,3:2}
    yield 'read','''l_uint32 end=5;
    data[0]=GET_DATA_FOUR_BYTES(data,end-2);''',{0:14}
    yield 'copy','''l_uint32 n=5;
    SET_DATA_FOUR_BYTES(data,n-2,57);
    data[4]=GET_DATA_FOUR_BYTES(data,n-2);''',{3:57,4:57}
    yield 'control','''l_uint32 n=5;
    l_uint32 v=GET_DATA_FOUR_BYTES(data,n-1);
    (void)v;''',{}


def generate():
    for key,action,updates in cases():
        for lang in ('c','cpp'):
            src='#include <alltypes.h>\n'
            src+=('extern "C" ' if lang=='cpp' else '')+'void observe_integer(int,int);\n'
            src+='int main(void) {\n    l_uint32 data[6]={'+','.join(map(str,initial))+'};\n'
            src+='    '+action+'\n'
            expected=[]
            for i,v in enumerate(initial):
                expected.append([src.count('\n')+1,updates.get(i,v)])
                src+=f'    observe_integer(data[{i}],__LINE__);\n'
            yield f'word-{key}-{lang}',lang,src+'    return 0;\n}\n',expected
