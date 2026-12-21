"""Post-hoc native check of which previously observed memory slots actually changed."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
from scope import obj,save,digest
from samples import cases,select_origin

TARGETS={'libxmp':('int left=',('m.pos',)),'sndfile':('c2s_array(',('dst[0]','dst[1]','dst[2]')),
         'hdf5':('H5VM_vector_inc(',('a[0]','a[1]','a[2]','b[0]','b[1]','b[2]')),
         'assimp':(']=1;',('c.r','c.g','c.b','c.a'))}


def augmented(name,label,source,values):
    if name not in TARGETS or (name=='hdf5' and not label.startswith('inc')):return None
    token,fields=TARGETS[name]
    lines=source.splitlines()
    location,=[i for i,t in enumerate(lines) if token in t]
    assert set(fields)<={f for f,v in values}
    lines[location:location]=[f'  observe_integer((int)({expr}),{-i});' for i,expr in enumerate(fields,1)]
    return '\n'.join(lines)+'\n'


def compare(data,spec,original):
    initial={}
    for entry,old in zip(data,original,strict=True):
        assert entry['exit']==0 and entry['result']==0
        assert entry['output'].endswith(old['output'])
        lines=entry['output'].removesuffix(old['output']).splitlines()
        before={}
        fields=TARGETS[spec][1]
        for i,(line,expr) in enumerate(zip(lines,fields,strict=True),1):
            key,value=map(int,line.split())
            assert key==-i
            before[expr]=value
        if initial:assert initial==before
        initial=before
    return initial


def run(work):
    for n in TARGETS:
        folder=work/'receipts'/n
        k,item,root,compiler=select_origin(folder,n)
        for label,_,_,values in cases(n,root):
            d=folder/'samples'/label
            meta=obj(d/'input.json')
            orig=d/('main.'+meta['lang'])
            changed=augmented(n,label,orig.read_text(),values)
            if not changed:continue
            baseline=d/('before.'+meta['lang'])
            baseline.write_text(changed)
            trials=[]
            old=obj(d/'native.json')
            for run in old:
                with TemporaryDirectory(dir=work) as tmp:
                    exe=Path(tmp)/'probe'
                    cmd=[str(baseline) if s==str(orig) else s for s in run['command'][:-1]]+[str(exe)]
                    assert cmd.count(str(baseline))==1
                    p=subprocess.run(cmd,cwd=item['directory'],capture_output=True,timeout=180,check=True)
                    q=subprocess.run([str(exe)],cwd=tmp,capture_output=True,text=True,timeout=20,check=True)
                    trials.append(dict(command=cmd,exit=p.returncode,result=q.returncode,output=q.stdout,binary=digest(exe)))
            record=dict(source=digest(baseline),trials=trials,initial=compare(trials,n,old))
            save(d/'before.json',record)
            print(n,label,record['initial'],flush=True)


if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    a=p.parse_args()
    run(a.work.resolve())
