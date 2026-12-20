"""Prepare native readings, then compare the C/C++ analyzer on the identical source."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import probes
from reference import room, job_count, save, digest, load
import numeric

def freeze(folder,group):
    room(folder.parent)
    folder.mkdir()
    (folder/'output.c').write_text(numeric.helper)
    module=__import__(group)
    cases={}
    for name,lang,txt,readings in getattr(module,group)():
        assert name not in cases and lang in ('c','cpp')
        p=folder/name
        p.mkdir()
        unit=p/('main.'+lang)
        unit.write_text(txt)
        assert [n for n,_ in readings]==[i for i,v in enumerate(txt.splitlines(),1) if v.strip().startswith('observe_integer(')]
        cases[name]=dict(lang=lang,sha=digest(unit),expected=readings)
    save(folder/'plan.json',dict(group=group,cases=cases,support=digest(folder/'output.c'),
        generator=digest(Path(module.__file__))))
    print('plan',digest(folder/'plan.json'),len(cases),'builds',sum(len(r['expected']) for r in cases.values()),'readings',flush=True)
    with ThreadPoolExecutor(max_workers=job_count()) as pool:
        trials=dict(pool.map(lambda kv:numeric.ground(folder,*kv),cases.items()))
    save(folder/'reference.json',dict(plan=digest(folder/'plan.json'),trials=trials))
    print('All three native runs agree with the predictions.',flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('suite',type=Path)
    parser.add_argument('--freeze',choices=('probes','variants','checks','edges','guards','reserve'))
    parser.add_argument('--run',type=Path)
    parser.add_argument('--engine',type=Path,default=Path('engine'))
    parser.add_argument('--mode',choices=('auto','off'),default='auto')
    parser.add_argument('--only',nargs='+')
    args=parser.parse_args()
    if args.freeze:freeze(args.suite.resolve(),args.freeze)
    if args.run:numeric.run(args.suite.resolve(),args.engine.resolve(),args.run.resolve(),args.mode,args.only)
    if not args.freeze and not args.run:parser.error('use --freeze or --run')
