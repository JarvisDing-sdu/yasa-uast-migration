"""Predeclared transfer check on the installed OpenCV 4.10.0 macros. No library linkage."""
from pathlib import Path

library='opencv2/core/types_c.h'
header='0bab108b55e64c5f7b6a1faa3d8eb655591321efd7b30dc0a663201531f48900'
base=Path('/usr/include/opencv4')
initial=[11,12,13,14,15,16]


def cases():
    yield 'mat-element','int','mat','CV_MAT_ELEM(m,int,1,1)=81;', {4:81}
    yield 'image-element','int','image','CV_IMAGE_ELEM(&im,int,1,1)=82;', {4:82}
    yield 'mat-load','int','mat','data[0]=CV_MAT_ELEM(m,int,1,0);', {0:14}
    yield 'image-load','int','image','data[0]=CV_IMAGE_ELEM(&im,int,1,0);', {0:14}
    yield 'mat-short','short','mat','CV_MAT_ELEM(m,short,1,0)=85;', {3:85}
    yield 'image-short','short','image','CV_IMAGE_ELEM(&im,short,1,0)=86;', {3:86}
    yield 'mat-ref','int','mat','''int &x=CV_MAT_ELEM(m,int,0,1);
    int &y=CV_MAT_ELEM(m,int,1,1);
    y=89;
    x=87;''', {1:87,4:89}
    yield 'image-ref','int','image','''int &x=CV_IMAGE_ELEM(&im,int,0,1);
    int &y=CV_IMAGE_ELEM(&im,int,1,1);
    y=90;
    x=88;''', {1:88,4:90}
    yield 'mat-index','int','mat','''int n=0;
    CV_MAT_ELEM(m,int,1,n++)=91;
    data[2]=n;''', {2:1,3:91}
    yield 'image-index','int','image','''int n=0;
    CV_IMAGE_ELEM(&im,int,1,n++)=92;
    data[2]=n;''', {2:1,3:92}
    yield 'overlap','int','both','''CV_IMAGE_ELEM(&im,int,1,1)=93;
    data[1]=CV_MAT_ELEM(m,int,1,1);
    CV_MAT_ELEM(m,int,1,1)=94;
    data[0]=CV_IMAGE_ELEM(&im,int,1,1);''', {0:94,1:93,4:94}
    yield 'padding','int','both','''CV_IMAGE_ELEM(&im,int,1,0)=95;
    CV_MAT_ELEM(m,int,0,1)=96;''', {1:96,3:95}
    # Negative and direct controls use the same header and setup.
    yield 'read-only','int','both','''int a=CV_MAT_ELEM(m,int,1,1);
    int b=CV_IMAGE_ELEM(&im,int,1,1);
    (void)a;
    (void)b;''', {}
    yield 'direct','int','both','''(void)m;
    (void)im;
    data[4]=98;''', {4:98}


def generate():
    for name,typ,kind,action,changes in cases():
        src = '#include <'+library+'>\nextern "C" void observe_integer(int,int);\nint main() {\n'
        src += '    '+typ+' data[6]={'+','.join(map(str,initial))+'};\n'
        if kind in ('mat','both'):
            src += '''    CvMat m{};
    m.rows=2;
    m.cols=2;
    m.step=3*sizeof(data[0]);
    m.data.ptr=(unsigned char*)data;
'''
        if kind in ('image','both'):
            src += '''    IplImage im{};
    im.width=2;
    im.height=2;
    im.widthStep=3*sizeof(data[0]);
    im.imageData=(char*)data;
'''
        src += '    '+action+'\n'
        expected=[]
        for i,v in enumerate(initial):
            expected.append([src.count('\n')+1,changes.get(i,v)])
            src+=f'    observe_integer(data[{i}],__LINE__);\n'
        yield name,'cpp',src+'    return 0;\n}\n',expected
