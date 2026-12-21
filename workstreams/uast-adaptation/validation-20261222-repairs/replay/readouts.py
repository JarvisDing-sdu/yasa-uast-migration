"""Replay the fixed readouts. Never reuse an instrumented run as the control."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
from benchmark import BEFORE, AFTER, PLAN, sig, signature, save, obj, digest, require_space
from observe import observer, invoke
from controls import synthetic, header_check
from repair_cases import extra, prepare
from samples import cases


def sources(work):
    receipts = work/'receipts'
    previous = work/'before'/'receipts'
    for project in PLAN:
        root = work/'srcset'/project
        for label, *_ in cases(project, root):
            yield project, label, receipts/project/'samples'/label, previous/project/'samples'/label
    for label, *_ in synthetic():
        yield 'controls', label, receipts/'controls'/label, previous/'controls'/label
    for label, *_ in extra():
        yield 'extra', label, work/'extra'/label, None


def measure(work, jobs, engine=None):
    engine = engine or work/'candidate'
    assert sig(signature(engine)) == AFTER
    instrumented = observer(work,engine,AFTER)
    prepare(work)
    items = list(sources(work))
    assert len(items) == len(set(k[2] for k in items)) == 101
    def run(item):
        group, name, folder, prev = item
        folder = folder.resolve()
        spec = obj(folder/'input.json')
        main = folder/('main.'+spec['lang'])
        assert spec['source'] == digest(main)
        runs = obj(folder/'native.json')
        assert len(runs) == 2 and all(x['exit'] == 0 and not x.get('result', 0) for x in runs)
        if prev:
            for p in ['input.json','native.json','compile_commands.json','rules.json','profile.json',main.name]:
                assert digest(prev/p) == digest(folder/p)
        if name.startswith('header-') and not (folder/'dump.json').exists():
            entry, = obj(folder/'compile_commands.json')
            header_check(work,engine,folder,main,entry['arguments'][:-2])
        readings = {}
        for mode in ('auto','off'):
            require_space(work)
            control = invoke(work,folder,mode,'control',engine)
            sample = invoke(work,folder,mode,'observed',instrumented)
            assert control['canonical'] == sample['canonical'], (group, name, mode)
            assert not sample['parse']
            # c-family-runner.ts returns 2 for a partial analysis even when every
            # requested output is present. Keep it separate from complete.
            code = {'complete': 0, 'partial': 2}[sample['stage']]
            for label in ('control','observed'):
                request = obj(folder/mode/label/'request.json')
                assert request['code'] == code
                assert obj(folder/mode/label/'analysis-manifest.json')['status'] == sample['stage']
            score = sample['assessment']
            readings[mode] = dict(stage=sample['stage'],exit=code,backend=sample['frontend']['actual'],
                                  canonical=sample['canonical'],points=score['points'],other=score['other'])
        same = readings['auto']['points'] == readings['off']['points']
        failures = [p for p in readings['auto']['points'] if p['status'] != 'exact']
        print(group, name, 'same', same, 'mismatches', failures, flush=True)
        return dict(group=group,name=name,source=spec['source'],language=spec['lang'],readings=readings)
    with ThreadPoolExecutor(jobs) as pool:
        all_data = list(pool.map(run,items))
    assert sig(signature(engine)) == AFTER
    observer(work,engine,AFTER)
    save(work/'values.json',dict(engine=AFTER,baseline=BEFORE,samples=all_data))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('--engine',type=Path)
    p.add_argument('--jobs',type=int,choices=range(1,6),default=3)
    a = p.parse_args()
    measure(a.work.resolve(), a.jobs, a.engine.resolve() if a.engine else None)
