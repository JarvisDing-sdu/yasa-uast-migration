"""Additional minimizations chosen after seeing the projects. Never count these as project results."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from compression import zstd
from scope import digest, FINAL, obj, save, sha, sig, signature, require_space, identifiers
from observe import observer, invoke
from protocol import numeric
from export import command
from project import nodes


def synthetic():
    # Use a fixed array and no library models. Distinguish a read in the callee,
    # the write in the callee and a subsequent read of the same object by the caller.
    for typ,width in [('int','int'),('unsigned long','wide')]:
        for kind,n,code in [
            ('indices',2,'a[0]+=b[0]; a[1]+=b[1];'),
            ('deref',2,'*a += *b; *(a+1) += *(b+1);'),
            ('increments',2,'*a++ += *b++; *a++ += *b++;'),
            ('separated',2,'*a+=*b; ++a; ++b; *a+=*b;'),
            ('loop0',0,'while(n--) *a++ += *b++;'),
            ('loop1',1,'while(n--) *a++ += *b++;'),
            ('loop2',2,'while(n--) *a++ += *b++;'),
            ('indexedloop',2,'for(int i=0;i<n;++i) a[i]+=b[i];')]:
            before=f'static void step(int n,{typ} *a,const {typ} *b) {{ {code} }}'
            body=[f'{typ} lhs[3]={{7,9,11}}, rhs[3]={{3,5,8}};',f'step({n},lhs,rhs);']
            probes=[('lhs[0]',10 if n>0 else 7),('lhs[1]',14 if n>1 else 9),('lhs[2]',11),('rhs[0]',3),('rhs[1]',5)]
            yield 'write-'+width+'-'+kind,'c',[before],body,probes,{}
    for flag,code in [('direct','dst[0]=src[0]; dst[1]=src[1];'),
                      ('shift','dst[0]=(short)((src[0]-128)<<8); dst[1]=(short)((src[1]-128)<<8);'),
                      ('indexed','for(int i=0;i<n;++i) dst[i]=src[i];'),
                      ('shiftloop','for(int i=0;i<n;++i) dst[i]=(short)((src[i]-128)<<8);')]:
        for n in ([0,1,2] if 'for(' in code else [2]):
            value=[256,512] if 'shift' in flag else [129,130]
            yield 'copy-'+flag+str(n),'c',[
                'static void copy(const unsigned char *src,int n,short *dst) { '+code+' }'],[
                'unsigned char s[2]={129,130}; short d[3]={7,9,11};',f'copy(s,{n},d);'],[
                ('d[0]',value[0] if n>0 else 7),('d[1]',value[1] if n>1 else 9),('d[2]',11)],{}
    for init in ('literal','write'):
        for method in ('inline','dot','arrow','bound','read','subscript','addition'):
            start='Reader r={data,1,3};' if init=='literal' else 'Reader r; r.bytes=data; r.pos=1; r.size=3;'
            pre=['typedef struct { const unsigned char *bytes; long pos; long size; } Reader;']
            body=['unsigned char data[3]={13,27,42};',start]
            if method=='inline':
                body+=['int x=r.pos++;']
            else:
                field='(*p).pos' if method=='dot' else 'p->pos'
                val={'bound':'p->size-p->pos','read':'p->bytes[p->pos]','subscript':'p->bytes[p->pos++]',
                     'addition':'*(p->bytes+p->pos++)'}.get(method,field+'++')
                pre+=['static int step(Reader *p){ return '+val+'; }']
                body+=['int x=step(&r);']
            answer={'read':27,'bound':2,'subscript':27,'addition':27}.get(method,1)
            yield 'cursor-'+init+'-'+method,'c',pre,body,[
                ('x',answer),('r.pos',1 if method in ('bound','read') else 2),('r.size',3)],{}
    for marked in (False,True):
        for angle in (False,True):
            directive='<local/inner.h>' if angle else '"inner.h"'
            hdr={'local/wrap.h':('#pragma GCC system_header\n' if marked else '\n')+'#include '+directive+'\n',
                 'local/inner.h':'inline int bump(int x) { return x+2; }\n'}
            tag='header-'+('pragma' if marked else 'plain')+'-'+('angle' if angle else 'quoted')
            yield tag,'cpp',['#include "local/wrap.h"'],['int out=bump(5);'],[('out',7)],hdr


def render(lang,pre,body,values):
    lines=pre+['#ifdef __cplusplus','extern "C"','#endif','void observe_integer(int,int);','int main(void){']+['  '+x for x in body]
    checks=[]
    for expr,ref in values:
        i=len(lines)+1
        lines.append(f'  observe_integer((int)({expr}),{i});')
        checks.append([i,[ref]])
    lines+=['  return 0;','}']
    return '\n'.join(lines)+'\n',checks


def native(work,folder,lang,main,args,checks):
    ref=''.join(f'{n} {v[0]}\n' for n,v in checks)
    results=[]
    with TemporaryDirectory(dir=work) as tmp:
        path=Path(tmp)
        helper=path/('read.'+lang)
        helper.write_text(numeric.helper)
        for optimization in ('-O0','-O2'):
            exe=path/'read'
            cmd=[*args,optimization,str(main),str(helper),'-o',str(exe)]
            subprocess.run(cmd,check=True,cwd=folder,capture_output=True,timeout=30)
            result=subprocess.run([str(exe)],check=True,cwd=folder,capture_output=True,text=True,timeout=10)
            assert result.stdout==ref
            results.append(dict(exit=result.returncode,command=cmd,output=result.stdout,binary=digest(exe)))
    save(folder/'native.json',results)


def header_check(work,engine,folder,main,args):
    raw=subprocess.check_output([*args,'-E',str(main)],cwd=folder,timeout=30)
    ast=subprocess.check_output([*args,'-fsyntax-only','-Xclang','-ast-dump=json','-Xclang','-ast-dump-filter','-Xclang','bump',str(main)],
                                cwd=folder,timeout=30)
    assert json.loads(ast)['name']=='bump'
    (folder/'expanded.txt').write_bytes(raw)
    (folder/'declaration.json').write_bytes(ast)
    result={}
    for mode in ('auto','off'):
        dest=folder/('dump-'+mode+'.json')
        cmd=command(folder/'compile_commands.json',main,dest,'--dumpAST')
        if mode=='off':cmd+=['--nativeExtractor','off']
        proc=subprocess.run(cmd,cwd=engine,capture_output=True,timeout=60)
        assert proc.returncode==0,proc.stderr
        dumped=obj(dest)
        ns=list(nodes(dumped))
        defs=[x for x in ns if x.get('type')=='FunctionDefinition' and (x.get('id') or {}).get('name')=='bump']
        calls=[x for x in ns if x.get('type')=='CallExpression' and (x.get('callee') or {}).get('name')=='bump']
        result[mode]=dict(command=cmd,code=proc.returncode,sha=digest(dest),definition=len(defs),call=len(calls),
            backend=dumped['_meta']['compilerDump']['frontend']['actual'],partial=dumped['_meta']['clangBackend']['unsupported'])
    save(folder/'dump.json',result)
    print(folder.name,'defs',[(m,v['definition']) for m,v in result.items()],flush=True)


def run(work,engine):
    obs=observer(work,engine,FINAL)
    base=work/'receipts'/'controls'
    base.mkdir(exist_ok=True)
    for tag,lang,pre,body,values,hdr in synthetic():
        require_space(work)
        folder=base/tag
        folder.mkdir(exist_ok=True)
        main=folder/('main.'+lang)
        text,checks=render(lang,pre,body,values)
        if (folder/'input.json').exists():
            assert main.read_text()==text
        else:
            main.write_text(text)
            for f,data in hdr.items():
                (folder/f).parent.mkdir(exist_ok=True)
                (folder/f).write_text(data)
            args=[os.environ['CC' if lang=='c' else 'CXX'],'-std=gnu99' if lang=='c' else '-std=c++17','-I'+str(folder)]
            entry=dict(directory=str(folder),file=str(main),arguments=[*args,'-c',str(main)])
            save(folder/'compile_commands.json',[entry])
            save(folder/'profile.json',dict(version=1,profileId=tag,units=[dict(entryId=identifiers(entry),domainId=tag)]))
            save(folder/'rules.json',[dict(checkerIds=['taint_flow_c_cpp_input'],sources={},sinks={})])
            native(work,folder,lang,main,args,checks)
            if hdr:header_check(work,engine,folder,main,args)
            save(folder/'input.json',dict(name=tag,lang=lang,source=digest(main),expected=checks,read=values))
    summary={}
    for tag,lang,_,_,_,_ in synthetic():
        folder=base/tag
        for mode in ('auto','off'):
            plain=invoke(work,folder,mode,'control',engine)
            test=invoke(work,folder,mode,'observed',obs)
            assert plain['canonical']==test['canonical']
            score=test['assessment']
            summary.setdefault(tag,{})[mode]=[p['seen'] for p in score['points']]
        print(tag,summary[tag]['auto'],'same across frontends',summary[tag]['auto']==summary[tag]['off'],flush=True)
    save(base/'results.json',summary)
    assert sig(signature(engine))==FINAL


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('work',type=Path)
    ap.add_argument('--engine',type=Path,default=Path('engine'))
    a=ap.parse_args()
    run(a.work.resolve(),a.engine.resolve())
