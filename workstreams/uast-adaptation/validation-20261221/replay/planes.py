"""A fixed readback contract for array elements reached via integer or byte offsets."""
header = '55cc73f69b93ade511a1be6c13d31d956fd3e68776fcfab559f4f0d3bd53db09'
archive = '81e6518f2c4656fdeaf18a018f135e96a96e7f66dbe1c1f05860dd94772176cc'
project_paths = ('exr-build/src/lib/OpenEXR', 'exr/src/lib/OpenEXR', 'exr-build/cmake',
                 'exr/src/lib/Iex', 'exr/src/lib/IlmThread', 'exr/src/lib/OpenEXRCore',
                 'exr-deps/include', 'exr-deps/include/Imath')
library = 'OPENEXR_IMF_INTERNAL_NAMESPACE::sampleCount'
initial = [11,12,13,14,15,16]
stride_body = '''int& cell(char *base, int dx, int dy, int x, int y) {
    char *bytes = base + y*dy + x*dx;
    int *dst = (int*)bytes;
    return *dst;
}'''
c_body = '''void store(unsigned char *base, int dx, int dy, int x, int y, int value) {
    unsigned char *bytes = base + y*dy + x*dx;
    int *dst = (int*)bytes;
    *dst = value;
}'''


def cases():
    # For each case the last argument is the manually specified final array.
    fixed = [11,12,13,14,29,16]
    yield 'row-typed', 'cpp', 'int& cell(int *p,int w,int x,int y){return p[x+y*w];}', \
        'cell(data,3,1,1)=29;', fixed
    yield 'cast-local', 'cpp', 'int& cell(char *p){int *q=(int*)p;return *q;}', \
        'cell((char*)data)=29;', [29,12,13,14,15,16]
    yield 'one-offset', 'cpp', 'int& cell(char *p,int n){char *r=p+n;int *q=(int*)r;return *q;}', \
        'cell((char*)data,4*sizeof(int))=29;', fixed
    yield 'two-steps', 'cpp', stride_body, 'cell((char*)data,sizeof(int),3*sizeof(int),1,1)=29;', fixed
    yield 'row-local', 'cpp', '''int& cell(int *p,int w,int x,int y){
    int *row=p+y*w;
    int *entry=row+x;
    return *entry;
}''', 'cell(data,3,1,1)=29;', fixed
    yield 'two-refs', 'cpp', stride_body, '''int &top=cell((char*)data,sizeof(int),3*sizeof(int),1,0);
    int &bottom=cell((char*)data,sizeof(int),3*sizeof(int),1,1);
    bottom=37;
    top=31;''', [11,31,13,14,37,16]
    yield 'same-ref', 'cpp', stride_body, '''int &a=cell((char*)data,sizeof(int),3*sizeof(int),2,0);
    int &b=cell((char*)data,2*sizeof(int),sizeof(int),1,0);
    b=41;
    a=43;''', [11,12,43,14,15,16]
    yield 'store-c', 'c', c_body, 'store((unsigned char*)data,sizeof(int),3*sizeof(int),1,1,29);', fixed
    yield 'element-size-c', 'c', c_body, 'store((unsigned char*)data,sizeof(*data),2*sizeof(data[0]),1,2,47);', [11,12,13,14,15,47]
    yield 'reverse-add-c', 'c', '', '*((int*)(sizeof(int)*3+(char*)data))=47;', [11,12,13,47,15,16]
    yield 'advance-c', 'c', '', '''int *start=data+1;
    unsigned char *p=(unsigned char*)start;
    int *q=(int*)(p+sizeof(*data)*2);
    *q=49;''', [11,12,13,49,15,16]
    yield 'backward-c', 'c', '', '''int *start=data+4;
    unsigned char *p=(unsigned char*)start;
    int *q=(int*)(p-sizeof(int)*2);
    *q=51;''', [11,12,51,14,15,16]
    yield 'sum-c', 'c', '', '*(int*)((char*)data+(sizeof(int)+2*sizeof(int)))=53;', [11,12,13,53,15,16]
    yield 'position-once-c', 'c', c_body, '''int x=1;
    store((unsigned char*)data,sizeof(int),3*sizeof(int),x++,1,55);
    data[0]=x;''', [2,12,13,14,55,16]
    yield 'offset-in-short-array-c', 'c', '', '*(short*)((char*)data+sizeof(short)*2)=57;', [11,12,57,14,15,16]
    yield 'float-storage-cpp', 'cpp', '', '*(float*)((char*)data+sizeof(float)*5)=59;', [11,12,13,14,15,59]
    for scenario, action, final in [
        ('row', 'read((char*)data,sizeof(int),3*sizeof(int),1,1)=29;', fixed),
        ('column', 'read((char*)data,2*sizeof(int),sizeof(int),2,1)=31;', [11,12,13,14,15,31]),
        ('first', 'read((char*)data,sizeof(int),2*sizeof(int),0,0)=33;', [33,12,13,14,15,16]),
        ('padded', 'read((char*)data,sizeof(int),4*sizeof(int),0,1)=35;', [11,12,13,14,35,16]),
        ('two', '''read((char*)data,sizeof(int),3*sizeof(int),2,0)=37;
    read((char*)data,sizeof(int),3*sizeof(int),0,1)=39;''', [11,12,37,39,15,16]),
        ('alias', '''int &one=read((char*)data,sizeof(int),3*sizeof(int),1,1);
    int &two=read((char*)data,2*sizeof(int),sizeof(int),2,0);
    one=47;
    two=49;''', [11,12,13,14,49,16]),
    ]:
        yield 'exr-'+scenario, 'cpp', '#include "ImfMisc.h"', action.replace('read(',library+'('), final


def generate():
    for name,lang,helper,action,final in cases():
        assert len(final)==len(initial)
        typ = {'offset-in-short-array-c':'short','float-storage-cpp':'float'}.get(name, 'int')
        src = ('extern "C" ' if lang=='cpp' else '') + 'void observe_integer(int,int);\n'
        src += helper + '\nint main(void) {\n'
        src += '    '+typ+' data[6]={'+','.join(map(str,initial))+'};\n    '+action+'\n'
        expected = []
        for i,n in enumerate(final):
            expected.append([src.count('\n')+1,n])
            src+=f'    observe_integer(data[{i}],__LINE__);\n'
        yield name, lang, src + '    return 0;\n}\n', expected
