"""Offline by default. Never run an archived executable or modify an Engine checkout."""
from collections import Counter
from pathlib import Path
import argparse,json,sys,zipfile
if sys.version_info < (3,12) or not __debug__:
    raise SystemExit('Use Python 3.12+ with assertions enabled')
import catalog,check_live,check_pairs,control,final,final_projects,projects,recheck,supplement
import test_replay,test_verification,versions,viewer,visits
from compare import signature
from reference import digest,here,sha
from recheck import obj,sig
from catalog import archive
folder=here.parent/'evidence'

def by_language(suites):
    buckets={}
    for row,_ in catalog.library(*suites):
        g=row['group']
        kind='marker' if g in recheck.groups[:5] else 'integer' if g in recheck.numeric_groups else g
        counts=buckets.setdefault(kind,{}).setdefault(row['language'],Counter())
        counts['builds']+=1
        counts['checks']+=row['checks']
        assert row['reference']==row['native']==row['cli']
        if row['base_run']:
            counts['priorExactBuilds']+=row['base_correct']
        if kind in ('marker','integer','headers'):
            left,right=row['before'],row['reference']
            if kind=='integer':
                left,right=map(json.loads,(left,right))
            counts['priorExactChecks']+=sum(x==y for x,y in zip(left,right,strict=True))
    return buckets

def compute(engine=None):
    base=archive('behavior')
    latest=archive('final')
    both=final.together(base,latest)
    version=obj(both/'v10/versions.json')
    previous=here.parents[1]/'validation-20261220/evidence/records.zip'
    if previous.is_file():
        with zipfile.ZipFile(previous) as archive_file:
            assert archive_file.read('patches/final23.patch')==(base/'baseline.patch').read_bytes()
    if engine is not None:
        built=versions.verify(engine,latest/'v10',last=10)
        assert version==built and sig(signature(engine))==version['versions']['10']['signature']
        print('11 snapshots reconstructed, checkout and native extractor matched',flush=True)
    history=recheck.all_rounds(base,obj(base/'versions.json')['versions'])
    aux=supplement.checks(base)
    history['extra']=aux
    history['controls']=control.check(base,archive('controls'))
    print('Rechecked',len(history['rounds']),'baseline, intermediate and pre-location-fix runs',flush=True)
    suites=catalog.suites(both)
    root,seq,grid,pair=suites
    history['visits']=visits.check(seq[0],base)
    history['permutations']=visits.check(grid[0],base,'permutations4')
    challenges=test_verification.run(base,seq[0])
    current=final.check(both)
    current['paired']=check_pairs.check(pair,both)
    print('Observed and ordinary workers, marker endpoints, header lines and repeated calls checked',flush=True)
    csv=catalog.table(suites)
    counts=Counter()
    for row,_ in catalog.library(*suites):
        counts[row['group']]+=1
    prior=archive('projects')
    previous=projects.check(prior,base)
    real=archive('export-final')
    exports=final_projects.check(real,both,prior,previous)
    rerun=archive('rerun')
    checkout=check_live.check(rerun,suites)
    if engine is not None:
        for name,value in checkout['sharedFiles'].items():assert digest(engine/name)==value
    challenges+=test_replay.run(suites,rerun,real)
    front=history['totals']
    # The final per-case rows, including every actual value and line, have
    # been matched against the earlier edition by final.check.
    selected=current['paired']['pairs10auto']
    assert selected['correct']==selected['pairs']
    headers=current['headers']['header10-auto']
    evidence=current['anchors']['check10-auto-dev']
    control_pairs=current['controls']['pairs']
    for key in ('visits','permutations','paired'):
        control_pairs+=sum(r['controlPairs'] for r in current[key].values())
    assert checkout['all']['controls']==control_pairs
    assert checkout['all']['builds']==sum(counts.values())
    assert checkout['all']['observedSteps']==2*(headers['steps']+evidence['steps']+selected['locations']['steps'])
    milestones=dict(
        programBuilds=sum(counts.values()),byGroup=dict(counts),controls=control_pairs,verifierTests=challenges,
        checkout=checkout,byLanguage=by_language(suites),
        marker={'before':front['before']['marker'],'after':front['native']['marker']},
        integer={'before':front['before']['integer'],'after':front['native']['integer']},
        visits=dict(before=history['visits']['visits0'],after=current['visits']['visits10auto']),
        permutations=dict(before=history['permutations']['visits0'],after=current['permutations']['visits10auto']),
        joint=selected,headers=headers,anchors=evidence,export=exports['totals'],
        constructorOrigins=exports['constructorLocations'])
    assert all(0==v for v in [front['native']['marker']['wrong'],front['native']['integer']['wrong'],
                              selected['wrongInteger'],selected['wrongMarker']])
    print('Reconstructed',milestones['programBuilds'],'builds,',control_pairs,'worker pairs,',
          challenges,'verifier self-tests,',exports['totals']['units'],'project entries',flush=True)
    return (dict(summary=milestones,engine=version,final=current,projects=exports,
                 earlier=history,priorProjects=previous),csv,viewer.render(suites))

def manifest():
    files=sorted([f for f in here.iterdir() if f.suffix in ('.py','.sh','.cjs','.html')]+
                 [f for f in folder.iterdir() if f.suffix in ('.xz','.json','.csv','.html')])
    return ''.join(f'{digest(f)}  {f.relative_to(here.parent)}\n' for f in files).encode()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check-engine',type=Path,help='also verify local Git overlays and current Engine source signature')
    parser.add_argument('--record',action='store_true',help='maintainers only: regenerate summaries from checked archives')
    args=parser.parse_args()
    checks=folder/'SHA256SUMS'
    if not args.record:
        if checks.read_bytes()!=manifest():raise SystemExit('Evidence or verifier has changed. Check SHA256SUMS first.')
    data,table,page=compute(args.check_engine.resolve() if args.check_engine else None)
    output=(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode()
    if args.record:
        (folder/'results.json').write_bytes(output)
        (folder/'cases.csv').write_bytes(table)
        (folder/'examples.html').write_bytes(page)
        checks.write_bytes(manifest())
    assert output==(folder/'results.json').read_bytes()
    assert table==(folder/'cases.csv').read_bytes()
    assert page==(folder/'examples.html').read_bytes()
    assert checks.read_bytes()==manifest()
    print('Verified results.json, cases.csv, examples.html and SHA256SUMS')

if __name__=='__main__':main()
