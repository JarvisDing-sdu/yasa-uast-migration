"""Replay frozen suites on one Engine snapshot, with and without a test observer."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import collect, paths
from compare import signature
from reference import digest, job_count, load, save, room
from recheck import sig
import control, numeric

suites={'dev':'probes','var':'variants','check':'checks','edge':'edges','guard':'guards',
        'paths':'paths','aliases':'aliases','reserve':'reserve'}
multi={'paths','aliases'}

def init(folder,group):
    if group=='paths': paths.freeze(folder)
    elif group=='aliases':
        import aliases
        aliases.freeze(folder)
    else: collect.freeze(folder,suites[group])

def tools():
    return {cmd:subprocess.check_output([cmd,'--version'],text=True).splitlines()[0]
            for cmd in ('clang','clang++','gcc','g++','node','python3')}

def check_pair(root,engine,out,run,group,case,item,off):
    base=root/run/case
    source=root/group/case/('main.'+item['lang'])
    control.no_observer(root,engine,out,(run,group,case,item['lang'],item['sha']),off)
    result={}
    for key,report in [('observed',base/'report'),('clean',out/run/case/'report')]:
        measured=control.measured(report,str(source),str(report))
        result[key]={field:sig(value) for field,value in measured.items()}
    assert result['observed']==result['clean'],(run,case,result)
    return dict(run=run,case=case,hashes=result['observed'])

def run_all(root,engine,tag,groups,modes):
    root.mkdir(exist_ok=True,parents=True)
    room(root)
    source=signature(engine)
    assert not (engine/numeric.observer).exists()
    controls=root/(tag+'-control')
    controls.mkdir()
    save(controls/'code.json',source)
    save(controls/'toolchain.json',tools())
    for group in groups:
        folder=root/group
        if not folder.exists():init(folder,group)
        plan=load(folder/'plan.json')
        assert plan['group']==suites[group] and digest(folder/'plan.json')==load(folder/'reference.json')['plan']
        for mode in modes:
            run=f'{tag}-{mode}-{group}'
            assert signature(engine)==source
            if group in multi: paths.run(folder,engine,root/run,mode)
            else:numeric.run(folder,engine,root/run,mode,None)
            assert load(root/run/'run.json')['engine']==source
            with ThreadPoolExecutor(max_workers=job_count()) as pool:
                pairs=list(pool.map(lambda kv:check_pair(root,engine,controls,run,group,*kv,mode=='off'),plan['cases'].items()))
            save(controls/(run+'.json'),pairs)
            assert signature(engine)==source
            print(run,'paired',len(pairs),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('--engine',type=Path,default=Path('engine'))
    p.add_argument('--tag',default='final')
    p.add_argument('--groups',choices=list(suites),nargs='+',default=list(suites))
    p.add_argument('--modes',choices=['auto','off'],nargs='+',default=['auto','off'])
    a=p.parse_args()
    assert a.tag.isalnum() and len(set(a.groups))==len(a.groups) and len(set(a.modes))==len(a.modes)
    run_all(a.root.resolve(),a.engine.resolve(),a.tag,a.groups,a.modes)
