"""Package reproducibility records without binaries, external libraries or compiler caches."""
import argparse
from pathlib import Path

from protocol import (FINAL, GROUPS, MID, MODES, OLD, Pack, ROOT, WITNESSES, digest, obj,
                      previous, record, sig)
from project import payload


def witness(pack, dest, folder, name):
    unit, = obj(folder/'auto'/name/'observed/report/analysis-manifest.json')['units']
    member = Path('auto')/name/'observed/report/units'/unit['unitId']/'native/tree.json'
    pack.add(dest/member, folder/member)


def intermediate(pack, dest, folder):
    spec = obj(folder/'run.json')
    assert not spec['paired']
    for filename in ('run.json', 'worker.json'):
        pack.add(dest/filename, folder/filename)
    for mode in spec['modes']:
        pack.add(dest/(mode+'.json'), folder/(mode+'.json'))
        for name in spec['selection']:
            base = Path(mode)/name
            report = base/'observed/report'
            for name2 in ('compile_commands.json', 'rules.json', 'profile.json',
                          'observed/measure.jsonl', 'observed/request.json', 'observed/result.json'):
                pack.add(dest/base/name2, folder/base/name2)
            unit, = obj(folder/report/'analysis-manifest.json')['units']
            for asset in ('analysis-manifest.json', 'callgraph.json', 'report.sarif',
                          'units/'+unit['unitId']+'/uast.json'):
                pack.add(dest/report/asset, folder/report/asset)


def paired(work, records, target):
    pack = Pack()
    transitions = dict(lifetimes=work/'fix3-lifetimes',nested=work/'fix1-nested',gates=records/'paired/gates')
    for group, module in GROUPS.items():
        source = work/group
        plan = previous.native_programs(source, module)
        for name in ('plan.json','reference.json'):
            pack.add(Path('inputs')/group/name,source/name)
        for name, item in plan['cases'].items():
            src=source/name/('main.'+item['lang'])
            assert digest(src)==item['sha']
            pack.add(Path('inputs')/group/name/src.name,src)
        for stage,folder,version in [('before',work/('before-'+group),OLD),
                                     ('final',records/'verified'/group,FINAL)]:
            assert sig(obj(folder/'worker.json')['engine'])==version
            dest=Path(stage)/group
            record(pack,dest,folder,plan,group)
            if group in WITNESSES:
                witness(pack,dest,folder,WITNESSES[group])
        if group in transitions:
            folder=transitions[group]
            assert sig(obj(folder/'worker.json')['engine'])==MID[group]
            if group=='gates':
                record(pack,Path('middle')/group,folder,plan,group)
            else:
                intermediate(pack,Path('middle')/group,folder)
    pack.save(target/'paired.tar.xz')


def projects(records, old, target):
    pack = Pack()
    # One real unit from each library accompanies the full batch receipts.
    for name, example in [('recast','Recast/Source/Recast.cpp'), ('webp','src/dsp/yuv.c')]:
        folder = records/'projects'/name
        for file in ('inputs.json','comparison.json','bulk/manifest.json'):
            pack.add(Path(name)/file,folder/file)
        detail = obj(folder/'comparison.json')
        assert detail['engine']==FINAL
        row, = [r for r in detail['rows'] if r['source']==example]
        entry, = [r for r in obj(folder/'bulk/manifest.json')['results'] if r['entryId']==row['entry']]
        pack.add(name+'/example.json',payload(folder/'bulk',entry))
        if name=='recast':
            pack.add(name+'/before.json',payload(old,entry))
    pack.save(target/'projects.tar.xz')


def previous_runs(records, target):
    pack=Pack()
    for name, groups in [('replayed',previous.round13),('rechecked',previous.GROUPS)]:
        for group in groups:
            src=records/name/(group+'.json')
            assert obj(src)['inputs']['engine']==FINAL
            pack.add(('history' if name=='replayed' else 'rechecked')+'/'+src.name,src)
    pack.save(target/'regression.tar.xz')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('kind',choices=['paired','projects','regression'])
    p.add_argument('records',type=Path)
    p.add_argument('--work',type=Path)
    p.add_argument('--old',type=Path)
    p.add_argument('--output',type=Path,default=ROOT/'evidence')
    a=p.parse_args()
    if a.kind=='paired':
        paired(a.work,a.records,a.output)
    elif a.kind=='projects':
        projects(a.records,a.old,a.output)
    else:
        previous_runs(a.records,a.output)
