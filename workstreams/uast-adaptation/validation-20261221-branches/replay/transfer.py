"""Follow-up header checks picked after the paired implementations were fixed."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess

from conditions import Trial
from freeze import digest, native, numeric, room, save, sig, signature

# Copy the exact public header as a project input. Only its dependencies go
# on the system include path, like the earlier checks with Recast.
HEADERS = {
    'opus': ('opus/celt/arch.h', 'opus/include/opus_types.h', 'opus/include/opus_defines.h'),
    'imath': ('imath/src/Imath/ImathFun.h', 'imath/src/Imath/ImathExport.h',
              'imath/src/Imath/ImathNamespace.h', 'imath/src/Imath/ImathPlatform.h',
              'imath-build/config/ImathConfig.h'),
}


def examples():
    for lib,lang,call in [('opus','c','IMIN(IMAX(x, low), high)'),
                          ('imath','cpp','IMATH_INTERNAL_NAMESPACE::clamp(x, low, high)')]:
        header = Path(HEADERS[lib][0]).name
        for value,slot in [(-4,2),(2,2),(4,4),(6,6),(11,6)]:
            initial = [10,17,21,25,33,38,41,47]
            body = (f'int x={value}, low=2, high=6;\nint slot={call};\n'
                    'int a[8]={'+','.join(map(str,initial))+'};\na[slot]=79;')
            initial[slot] = 79
            yield lib+'-'+str(value),Trial(lang,body,('slot',*(f'a[{i}]' for i in range(8))),
                                            ((slot,*initial),),f'#include "{header}"', lib)


def freeze(folder, libraries, engine, jobs):
    room(folder.parent)
    folder.mkdir()
    records, tasks = {}, []
    hashes = {rel:digest(libraries/rel) for sources in HEADERS.values() for rel in sources}
    code = sig(signature(engine))
    for name,case in examples():
        src,expected = case.build()
        file = folder/name/('main.'+case.lang)
        file.parent.mkdir()
        file.write_text(src)
        lib = case.header
        public = libraries / HEADERS[lib][0]
        (file.parent/public.name).write_bytes(public.read_bytes())
        options = []
        for directory in dict.fromkeys((libraries/p).parent for p in HEADERS[lib][1:]):
            options.extend(['-isystem', str(directory)])
        records[name] = dict(lang=case.lang, header=lib, runs=case.runs, options=options,
                             sha=digest(file), expected=expected)
        tasks.append((name,file,records[name]))
    versions={exe:subprocess.check_output([exe,'--version'],text=True).splitlines()[0]
              for exe in ('python3','node','clang','clang++','gcc','g++')}
    save(folder/'plan.json',dict(group='transfer',engine=code,generator=digest(Path(__file__)),versions=versions,
                                 headers=hashes,support=digest(numeric.here/'numeric.py'),cases=records))
    print('engine', code, 'plan', digest(folder/'plan.json'), flush=True)
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        trials = dict(pool.map(native,tasks))
    assert sig(signature(engine)) == code
    save(folder/'reference.json',dict(plan=digest(folder/'plan.json'),trials=trials))
    print('native checks', sum(map(len,trials.values())), flush=True)


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('--libraries',type=Path,required=True)
    p.add_argument('--engine',type=Path,default=Path('engine'))
    p.add_argument('--jobs',type=int,choices=range(1,5),default=2)
    a=p.parse_args()
    freeze(a.folder.resolve(),a.libraries.resolve(),a.engine.resolve(),a.jobs)
