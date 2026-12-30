"""Save the final replay, with full observer/control outputs and separate earlier attempts."""
import argparse
from pathlib import Path
from readback import catalog, digest, here, obj, sig, signature
from receipts import recheck, validated, latest, verify_inputs
from current import collect_type
from pack_final import Pack, headers, projects, tests, logs, include_runs, global_constructors


def cases(work,out):
    pack=Pack()
    for group,(module,before,after) in recheck.items():
        base=work/group
        plan=verify_inputs(base,module)
        for name in ('plan.json','reference.json','helper.c'):pack.include(work,base/name)
        for name,item in plan['cases'].items():
            pack.include(work,base/name/('main.'+item['lang']))
        for tag in ([before,after] if group=='aliases' else [after]):
            target=work/tag
            assert sig(obj(target/'worker.json')['engine'])==(latest if tag==after else validated)
            for name in ('run.json','auto.json','off.json'):pack.include(work,target/name)
            include_runs(pack,work,target,plan)
            logs(pack,work,tag+'.log')
    pack.dump('system-origin.json',{m:global_constructors(work/'vis12'/m/'mat-element/observed') for m in catalog.modes})
    pack.dump('type-proof.json',collect_type(work))
    logs(pack,work,'aliases-freeze.log','idx-pre.log','idx-retest.log','glib-pre.log','vis12-first.log')
    pack.save(out/'cases.tar.xz')


def trees(work,out):
    pack=Pack()
    for tag in ['models12','trees12']:
        for path in (work/tag).rglob('*'):
            if path.is_file() and path.suffix in ('.json','.c','.cpp'):pack.include(work,path)
    logs(pack,work,'trees12.log','trees12-quota.log','trees12-vision.log','models12.log','models12-first.log')
    pack.save(out/'trees.tar.xz')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('work',type=Path)
    stages=dict(cases=cases,trees=trees,headers=headers,projects=projects,tests=tests)
    cli.add_argument('targets',nargs='+',choices=list(stages))
    cli.add_argument('--engine',type=Path,default=Path('engine'))
    cli.add_argument('--out',type=Path,default=here.parent/'evidence/r12')
    args=cli.parse_args()
    assert sig(signature(args.engine.resolve()))==sig(obj(args.out/'engine.json'))==latest
    for name in args.targets:
        if name in ('cases','trees'):stages[name](args.work.resolve(),args.out.resolve())
        else:stages[name](args.work.resolve(),args.out.resolve(),'12')
