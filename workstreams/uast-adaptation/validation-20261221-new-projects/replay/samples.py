"""Read small values from code included verbatim from each release."""
import argparse
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from scope import PLAN, obj, digest, verify, save, identifiers, sig, snapshot, require_space
from protocol import numeric

def select_origin(folder, name):
    s,c=verify(folder)
    item=PLAN[name]
    root=Path(s['root'])
    k,cmd=next((k,c) for k,c in c.items() if c['file']==str(root/item['main']))
    args=cmd['arguments']
    assert args[-4]=='-o' and args[-2:]==['-c',cmd['file']]
    return k,cmd,root,args[:-4]


def cases(name,root):
    header=root/PLAN[name]['origin']
    if name=='libxmp':
        for label,p,rem,byte,after in [('inside',1,2,27,2),('end',3,0,-1,3),('before',-1,0,-1,-1)]:
            yield label,[str(header)],[
                'unsigned char bytes[3]={13,27,42};',f'MFILE m={{bytes,{p},3,0}};',
                'int left=(int)CAN_READ(&m);','int byte=mgetc(&m);'], [('left',rem),('byte',byte),('m.pos',after)]
    if name=='sndfile':
        for n in (0,1,2):
            for sign,typ,data,fn in [('unsigned','unsigned char','129,130','uc2s_array'),
                                     ('signed','signed char','1,2','sc2s_array')]:
                yield f'{sign}{n}',[str(header)],[
                    f'{typ} bytes[2]={{{data}}};','short dst[3]={7,9,11};',f'{fn}(bytes,{n},dst);'],[
                    ('dst[0]',256 if n>0 else 7),('dst[1]',512 if n>1 else 9),('dst[2]',11)]
    if name=='hdf5':
        for n in (0,1,2):
            yield 'inc'+str(n),['H5private.h',str(header)],[
                'hsize_t a[3]={7,9,11}, b[3]={3,5,8};',f'H5VM_vector_inc({n},a,b);'],[
                ('a[0]',10 if n>0 else 7),('a[1]',14 if n>1 else 9),('a[2]',11),
                ('b[0]',3),('b[1]',5),('b[2]',8)]
        for n,out in [(0,1),(1,3),(2,15)]:
            yield 'product'+str(n),['H5private.h',str(header)],[
                'hsize_t a[3]={3,5,8};',f'int answer=(int)H5VM_vector_reduce_product({n},a);'],[('answer',out)]
    if name=='openal':
        for label,x,lo,hi,ans in [('below',1,3,9,3),('inside',5,3,9,5),('above',14,3,9,9),('reversed',5,9,3,3)]:
            yield label,[str(header)], [f'int out=clampi({x},{lo},{hi});'],[('out',ans)]
    if name=='jolt':
        for label,x,sq,cu in [('negative',-3,9,-27),('zero',0,0,0),('positive',4,16,64)]:
            yield label,['Jolt/Jolt.h',str(header)],[
                f'int x={x};','int s=JPH::Square(x);','int t=JPH::Cubed(x);'],[('s',sq),('t',cu)]
    if name=='assimp':
        for i in (1,3):
            yield 'component'+str(i),['assimp/types.h'],[
                'aiColor4t<int> c(1,0,1,0);','const aiColor4t<int>& previous=c;',
                'int copy=previous[1];',f'c[{i}]=1;'],[
                ('copy',0),('c.r',1),('c.g',int(i==1)),('c.b',1),('c.a',int(i==3)),('previous[1]',int(i==1))]


def source(includes,body,values):
    lines=[f'#include "{p}"' for p in includes]+['#ifdef __cplusplus','extern "C"','#endif',
          'void observe_integer(int,int);','int main(void) {']+['  '+s for s in body]
    expected=[]
    for expr,n in values:
        index=len(lines)+1
        lines.append(f'  observe_integer((int)({expr}),{index});')
        expected.append([index,[n]])
    return '\n'.join([*lines,'  return 0;','}','']),expected


def setup(work,name):
    base=work/'receipts'/name
    key,item,root,compiler=select_origin(base,name)
    meta=obj(base/'scope.json')
    assert snapshot(root,obj(base/'target.json'))==meta['files']
    bank=base/'samples'
    bank.mkdir(exist_ok=True)
    suffix='c' if item['file'].endswith('.c') else 'cpp'
    helper=bank/('read.'+suffix)
    helper.write_text(numeric.helper)
    for label,headers,body,probes in cases(name,root):
        tag=name+'-'+label
        folder=bank/label
        folder.mkdir(exist_ok=True)
        main=folder/('main.'+suffix)
        text,expected=source(headers,body,probes)
        main.write_text(text)
        entry=dict(directory=item['directory'],file=str(main),arguments=[*compiler,'-c',str(main)])
        save(folder/'compile_commands.json',[entry])
        save(folder/'profile.json',dict(version=1,profileId=tag,units=[dict(entryId=identifiers(entry),domainId=tag)]))
        save(folder/'rules.json',[dict(checkerIds=['taint_flow_c_cpp_input'],sources={},sinks={})])
        save(folder/'input.json',dict(name=tag,lang=suffix,source=digest(main),origin=key,expected=expected,read=probes))
    require_space(work)


def execute(work,name):
    bank=work/'receipts'/name/'samples'
    key,item,root,compiler=select_origin(bank.parent,name)
    for label,*_ in cases(name,root):
        folder=bank/label
        spec=obj(folder/'input.json')
        main=folder/('main.'+spec['lang'])
        helper=bank/('read.'+spec['lang'])
        assert digest(main)==spec['source'] and helper.read_text()==numeric.helper
        output=''.join(f'{k} {ns[0]}\n' for k,ns in spec['expected'])
        runs=[]
        for extra in [[],['-O0']]:
            with TemporaryDirectory(dir=work) as temp:
                prog=Path(temp)/'read'
                cmd=[*compiler,*extra,'-ffunction-sections','-fdata-sections',str(main),str(helper),
                     '-Wl,--gc-sections','-lm','-o',str(prog)]
                p=subprocess.run(cmd,cwd=item['directory'],capture_output=True,text=True,timeout=180)
                r=dict(command=cmd,exit=p.returncode,stderr=p.stderr)
                runs.append(r)
                if p.returncode==0:
                    test=subprocess.run([str(prog)],capture_output=True,text=True,cwd=temp,timeout=20)
                    r.update(binary=digest(prog),result=test.returncode,output=test.stdout,errors=test.stderr)
                save(folder/'native.json',runs)
                if p.returncode or test.returncode or test.stdout!=output:
                    raise ValueError((name,label,p.stderr[-1400:],r.get('output'),output))
        print(name,label,len(spec['expected']),'values confirmed at target flags and -O0')


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('names',choices=PLAN,nargs='+')
    a=p.parse_args()
    for n in a.names:
        setup(a.work.resolve(),n)
    for n in a.names:
        execute(a.work.resolve(),n)
