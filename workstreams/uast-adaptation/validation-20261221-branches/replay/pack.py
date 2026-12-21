"""Pack the measured runs only. No dependencies, binaries, third-party headers or caches."""
import argparse
from pathlib import Path

from freeze import digest, obj
from bundle import Pack
from receipts import round13

# The two intermediate versions are retained solely for the cases that drove
# another change. Keep the original, undersampled guards next to the new trials.
BASE = {'first':'before','writes':'write-base','guards':'guard-base','thresholds':'threshold-base',
        'transfer':'transfer-before','variation':'variation-before','resample':'resample-before'}


def record(pack, dest, folder, plan, group):
    for f in ('worker.json','run.json','auto.json','off.json'):
        pack.add(dest/f,folder/f)
    run = obj(folder/'run.json')
    assert run['paired'] and run['selection']==list(plan['cases']) and run['modes']==['auto','off']
    for mode in run['modes']:
        for name in run['selection']:
            key=Path(mode)/name
            for f in ('compile_commands.json','profile.json','rules.json','observed/measure.jsonl','observed/result.json'):
                pack.add(dest/key/f,folder/key/f)
            assert not (folder/key/'control/measure.jsonl').exists()
            for label in ('control','observed'):
                case=key/label
                for f in ('request.json','report/analysis-manifest.json','report/callgraph.json','report/report.sarif'):
                    pack.add(dest/case/f,folder/case/f)
                unit,=obj(folder/case/'report/analysis-manifest.json')['units']
                path=case/'report/units'/unit['unitId']
                pack.add(dest/path/'uast.json',folder/path/'uast.json')
                if group=='first' and name in ('bounds-in-c','bounds-in-cpp') and label=='observed' and mode=='auto':
                    pack.add(dest/path/'native/tree.json',folder/path/'native/tree.json')


def pack_inputs(work, current, second, output):
    pack=Pack()
    for group,old in BASE.items():
        root=work/group
        plan=obj(root/'plan.json')
        for f in ('plan.json','reference.json'):
            pack.add(Path('inputs')/group/f,root/f)
        for name,item in plan['cases'].items():
            src=root/name/('main.'+item['lang'])
            assert digest(src)==item['sha']
            pack.add(Path('inputs')/group/name/src.name,src)
        for stage,location in [('before',work/old),('final',current/group)]:
            record(pack,Path(stage)/group,location,plan,group)
        if group=='transfer':
            record(pack,Path('initial')/group,work/'transfer-final',plan,group)
        if group=='variation':
            record(pack,Path('second')/group,second/group,plan,group)
    for name in ('initial.patch','second.patch'):
        pack.add(name,work/name)
    pack.save(output)


def pack_checks(work, output):
    pack=Pack()
    for name in ('recast13','recast14'):
        pack.add(name+'/manifest.json',work/name/'manifest.json')
    for name in ('project-input.json','project.json'):
        pack.add(name,work/name)
    for group in round13:
        pack.add('history/'+group+'.json',work/'history16'/(group+'.json'))
    pack.save(output)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--current',type=Path)
    p.add_argument('--second',type=Path)
    a=p.parse_args()
    if a.current and a.second:
        pack_inputs(a.work,a.current,a.second,a.output)
    elif not (a.current or a.second):
        pack_checks(a.work,a.output)
    else:
        p.error('supply both --current and --second for paired observations')
