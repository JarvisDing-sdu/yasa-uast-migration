"""Freeze inputs and check each expectation with Clang at O0/O2 and GCC at O2."""
import argparse
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import subprocess
import sys
from tempfile import TemporaryDirectory

import conditions
import guards
import thresholds
import variation
import resample
import writes
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent.parent/'validation-20261221/replay'))
from readback import digest, save, obj, numeric, room, signature, sig


def options(spec,glib):
    if spec.header=='glib':
        includes=subprocess.check_output(['pkg-config','--cflags-only-I','glib-2.0'],text=True).split()
        assert includes and all(flag.startswith('-I') for flag in includes)
        assert '-I'+str(glib) in includes
        return [part for flag in includes for part in ('-isystem',flag[2:])]+['-pthread']
    return []


def native(task):
    name,file,record=task
    lang=record['lang']
    actual=[]
    with TemporaryDirectory(dir=file.parent.parent) as tmp:
        helper=Path(tmp)/('helper.'+lang)
        helper.write_text(numeric.helper)
        for driver,opt in [('clang','-O0'),('clang','-O2'),('gcc','-O2')]:
            exe={'clang':'clang++','gcc':'g++'}[driver] if lang=='cpp' else driver
            flags=[numeric.standard(lang),opt,'-Wall','-Wextra','-Werror','-pedantic-errors',*record['options']]
            subprocess.run([exe,*flags,str(file),str(helper),'-o','program'],cwd=tmp,timeout=70,check=True)
            for index,row in enumerate(record['runs']):
                args=['different']*index
                output=subprocess.check_output(['./program',*args],text=True,cwd=tmp,timeout=5)
                assert output==''.join(f'{line} {v}\n' for (line,_),v in zip(record['expected'],row,strict=True)),(name,output,row)
                actual.append(dict(driver=exe,flags=flags,args=args,output=output))
    return name,actual


def freeze(root,glib,recast,jobs,group):
    room(root.parent)
    root.mkdir()
    records={}
    commands=[]
    versions={exe:subprocess.check_output([exe,'--version'],text=True).splitlines()[0]
              for exe in ('python3','node','clang','clang++','gcc','g++')}
    versions['glib']=subprocess.check_output(['pkg-config','--modversion','glib-2.0'],text=True).strip()
    for name,spec in group.examples():
        src,expected=spec.build()
        file=root/name/('main.'+spec.lang)
        file.parent.mkdir()
        file.write_text(src)
        assert name not in records
        if spec.header:
            rel,key=conditions.HEADERS[spec.header]
            origin={'glib':glib,'recast':recast}[spec.header]/rel
            assert digest(origin)==key
            if spec.header=='recast':
                (file.parent/origin.name).write_bytes(origin.read_bytes())
        info=dict(lang=spec.lang,header=spec.header,sha=digest(file),runs=spec.runs,expected=expected,
                  options=options(spec,glib))
        records[name]=info
        commands.append((name,file,info))
    assert len({r['sha'] for r in records.values()})==len(records)
    save(root/'plan.json',dict(group=group.__name__,generator=digest(Path(group.__file__)),versions=versions,
                                 headers=conditions.HEADERS,support=digest(numeric.here/'numeric.py'),cases=records))
    print('plan',digest(root/'plan.json'),len(records),'programs',flush=True)
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        trials=dict(pool.map(native,commands))
    save(root/'reference.json',dict(plan=digest(root/'plan.json'),trials=trials))
    print('matched native executions',sum(len(v) for v in trials.values()),flush=True)


if __name__=='__main__':
    if not __debug__:raise SystemExit('Assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    groups = {m.__name__:m for m in (conditions,writes,guards,thresholds,variation,resample)}
    p.add_argument('--group',choices=groups,default='conditions')
    p.add_argument('folder',type=Path)
    p.add_argument('--recast',type=Path,required=True)
    p.add_argument('--glib',type=Path,default=Path('/usr/include/glib-2.0'))
    p.add_argument('--jobs',type=int,default=2,choices=range(1,5))
    a=p.parse_args()
    freeze(a.folder.resolve(),a.glib.resolve(),a.recast.resolve(),a.jobs,groups[a.group])
