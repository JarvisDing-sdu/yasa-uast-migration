"""Replay last round's unedited programs against Clang and GCC, then re-read both sets of Engine outputs."""
from pathlib import Path
import argparse
from collections import Counter

from benchmark import AFTER, signature, sig, obj
from protocol import ROOT, Pack, open_archive, GROUPS, MODES, freeze, previous, record, run
from post import EXTRA

SETS = {**GROUPS, **{k:v[0] for k,v in EXTRA.items()}}
ORIGINALS = {'paired':list(GROUPS),'combinations':list(EXTRA)}


def prior_inputs():
    for archive, groups in ORIGINALS.items():
        source = open_archive(ROOT/'evidence'/(archive+'.tar.xz'))
        for name in groups:
            yield name, source/'inputs'/name


def mine(work, engine, recast, jobs):
    assert sig(signature(engine))==AFTER
    work.mkdir(exist_ok=True)
    for label, old in prior_inputs():
        raw = work/label
        result = work/('results-'+label)
        module = SETS[label]
        if not (raw/'reference.json').exists():
            freeze(raw,Path('/usr/include/glib-2.0'),recast,jobs,module)
        plan = previous.native_programs(raw,module)
        assert plan['cases']==obj(old/'plan.json')['cases']
        assert obj(raw/'reference.json')['trials']==obj(old/'reference.json')['trials']
        print('same inputs and native values',label,len(plan['cases']),flush=True)
        if not (result/'off.json').exists():
            run(raw,result,engine,MODES,jobs,True,None)
        assert sig(signature(engine))==AFTER


def archive(work, out):
    if out.exists():
        raise FileExistsError(out)
    bag = Pack()
    for label,module in SETS.items():
        folder = work/label
        result = work/('results-'+label)
        plan = previous.native_programs(folder,module)
        assert sig(obj(result/'worker.json')['engine'])==AFTER
        for name,case in plan['cases'].items():
            key = Path(name)/('main.'+case['lang'])
            bag.add(Path('inputs')/label/key,folder/key)
        for f in ('plan.json','reference.json'):
            bag.add(Path('inputs')/label/f,folder/f)
        record(bag,Path('recheck')/label,result,plan,label)
    bag.save(out)


def verify(out):
    bank = open_archive(out)
    # A separate label keeps the previous release's accepted digests unchanged.
    previous.VERSIONS['recheck'] = AFTER
    total = Counter()
    detail = {}
    for label, old in prior_inputs():
        folder = bank/'inputs'/label
        plan = previous.native_programs(folder,SETS[label])
        assert plan['cases']==obj(old/'plan.json')['cases']
        assert obj(folder/'reference.json')['trials']==obj(old/'reference.json')['trials']
        rows = previous.read_group(bank,label,plan,'recheck')
        stats = Counter(programs=len(plan['cases']),points=sum(len(c['expected']) for c in plan['cases'].values()))
        for mode in MODES:
            stats[mode] = sum(len(row['actual'])-len(row['wrong']) for (m,_),(row,*_) in rows.items() if mode==m)
        detail[label]=dict(stats)
        total.update(stats)
    assert total['programs']==223 and total['points']==751
    return dict(overall=dict(total),groups=detail)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    p.add_argument('--work',type=Path)
    p.add_argument('--recast',type=Path)
    p.add_argument('--engine',type=Path,default=Path('engine'))
    p.add_argument('--jobs',type=int,default=2,choices=range(1,6))
    args = p.parse_args()
    if args.work:
        assert args.recast
        mine(args.work.resolve(),args.engine.resolve(),args.recast.resolve(),args.jobs)
        archive(args.work.resolve(),args.output)
    print(verify(args.output),flush=True)
