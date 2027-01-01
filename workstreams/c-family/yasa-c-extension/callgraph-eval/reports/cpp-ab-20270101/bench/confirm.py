"""Independent repeat after regression runs, in reverse pair order."""
from pathlib import Path
from contextlib import redirect_stdout
import json,sys,csv
from check import inspect, compare
from summary import read, digest, stats, save_csv, ROOT, HERE
base=ROOT/'raw/jsoncpp'
prior=read(HERE/'parity.json')['datasets']['jsoncpp']['runs']['01A']
observations={'01A':prior}
comparisons=[]; against_first=[]; rows=[]; raw=[]
for i in range(11,22):
    order='BA' if i%2==0 else 'AB'
    pair=[]
    for side in order:
        k=f'{i}{side}'
        f=base/k
        metrics=read(f/'metrics.json')
        manifest=read(f/'report/analysis-manifest.json')
        assert manifest['inputs']==read(base/'01A/report/analysis-manifest.json')['inputs']
        assert metrics['command']==read(base/f'01{side}/metrics.json')['command']
        assert metrics['phase_timings']==read(f/'report/phase-timings.json')
        r=observations[k]=inspect('jsoncpp',k,3)
        ref=compare(observations,'01A',k,3)
        against_first.append(ref)
        raw.append(dict(round_id=k,warmup=i==11,order=order,wall_s=metrics['elapsed_s'],peak_tree_MiB=metrics['peak_rss_mib'],samples=metrics['samples'],sample_errors=metrics['sample_errors'],status=r['status'],exit_code=metrics['exit'],graph_sha256=r['graph_sha256'],reference_equal=ref['ok'],**{t:metrics['phase_timings'][t] for t in ('totalMs','preprocessMs','uastConversionMs','workerWallMs','callgraphBuildMs')}))
    pair=compare(observations,f'{i}A',f'{i}B',3)
    comparisons.append(pair)
    a,b=(read(base/(str(i)+s)/'metrics.json') for s in 'AB')
    if i>11:
        rows.append(dict(pair=i,order=order,A=a['elapsed_s'],B=b['elapsed_s'],A_MiB=a['peak_rss_mib'],B_MiB=b['peak_rss_mib'],paired_delta=a['elapsed_s']-b['elapsed_s'],all_checks=pair['ok']))
save_csv(HERE/'repeat-runs.csv',raw); save_csv(HERE/'repeat-pairs.csv',rows)
assert len(rows)==10 and all(raw[i]['order']==('BA' if ((i-2)//2)%2==0 else 'AB') for i in range(2,len(raw)))
def aggregate(a,b):
    return stats([r[a] for r in rows],[r[b] for r in rows]) | {'AB_delta':sorted(r[a]-r[b] for r in rows if r['order']=='AB')[2], 'BA_delta':sorted(r[a]-r[b] for r in rows if r['order']=='BA')[2]}
summary=dict(ok=all(x['ok'] for x in comparisons+against_first),discarded_pair=11,measured_pairs=list(range(12,22)),wall_s=aggregate('A','B'),peak_tree_MiB=aggregate('A_MiB','B_MiB'))
print(summary)
(HERE/'repeat.json').write_text(json.dumps(dict(**summary,comparisons=comparisons,vs_first=against_first,runs=observations),indent=2)+'\n')
if not summary['ok']:sys.exit(1)
