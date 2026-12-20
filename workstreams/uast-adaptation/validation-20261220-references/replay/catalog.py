"""Trial registry. The first score of a new group is immutable."""
from pathlib import Path
from matrix import suites, multi
here=Path(__file__).resolve().parent
root=here.parent
evidence=root/'evidence'
base_engine='906c7a83d9d86c63c96412b69767f89b6cb47a0d'
integration='9c8d2f76c10072c70fa8cf28c09727a354eabdb3'
base=dict(zip(suites,['pre','var0','check0','edge0','guard0','paths0','aliases0','reserve0'],strict=True))
first=dict(zip(suites,['pre','var1','check3','edge5','guard6a','paths6','aliases7','reserve8'],strict=True))
stages={
    'base':list(base.values()),
    'c1':['c1'],
    'r1':['r1','var1'],
    'r2':['var2'],
    'r3':['var3check','var3','r3','check3'],
    'r4':['check4'],
    'r5':['edge5'],
    'r6a':['edge6a','guard6a'],
    'r6':['guard6','edge6','paths6'],
    'r7':['paths7','aliases7'],
    'r8':['paths8','aliases8','reserve8'],
}
partial={'c1','var3check','edge6a'}
modes=['auto','off']
projects=['deflate','qhull','flac','glog','pugixml','opensubdiv','leptonica','exr','mesh']
def final(group,mode):
    return f'final-{mode}-{group}'
for group in suites:
    for mode in modes:stages['r8'].append(final(group,mode))
def suite_of(run):
    if run.startswith('final-'):return run.rsplit('-',1)[1]
    return next((g for g in suites if run.startswith(g)), 'dev')
def cases():
    for stage,runs in stages.items():
        for run in runs:
            yield stage,run,suite_of(run)
def project_folder(p):
    return 'refs2wide' if p=='exr' else 'refs1'
