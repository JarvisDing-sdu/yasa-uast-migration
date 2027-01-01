"""Aggregate the ordered, paired measurements. No dropped rounds or subtracted overhead."""
from pathlib import Path
import json,csv,statistics,hashlib
from collections import Counter
from statistics import median as med
ROOT=Path(__file__).resolve().parents[1]
HERE=ROOT/'bench'
def read(path):
    return json.loads(path.read_text())
def save_csv(dest,rows):
    with dest.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0])
        w.writeheader();w.writerows(rows)
def stats(x,y):
    assert len(x)==len(y)==10
    diff=[i-j for i,j in zip(x,y)]
    wins=sum(t>0 for t in diff)
    ma,mb=med(x),med(y)
    m=med(diff);mad=med(abs(t-m) for t in diff)
    ab,ba=med(diff[::2]),med(diff[1::2])
    ver='inconclusive'
    if wins>=8 and min(ab,ba)>0 and m>mad:ver='lower'
    if sum(t<0 for t in diff)>=8 and max(ab,ba)<0 and -m>mad:ver='higher'
    return dict(A_median=ma,B_median=mb,A_MAD=med(abs(t-ma) for t in x),B_MAD=med(abs(t-mb) for t in y),reduction_pct=100*(1-mb/ma),paired_A_minus_B=m,paired_MAD=mad,AB_delta=ab,BA_delta=ba,B_wins=wins,B_losses=sum(t<0 for t in diff),decision=ver)
def digest(path):
    with path.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def main():
    rows=[]; table=[]; pairs=[]; summary={}; stamps=[]
    checks=read(HERE/'parity.json')
    for name,n in [('abseil',14),('jsoncpp',3)]:
        base=ROOT/'raw'/name
        bytag={}
        expected_db=digest(ROOT/'inputs'/name/'compile_commands.json')
        expected_profile=digest(ROOT/'inputs'/name/'profile.json')
        section=checks['datasets'][name]
        for i in range(1,11):
            order='AB' if i%2 else 'BA'
            for seq,side in enumerate(order):
                tag=f'{i:02}{side}'
                item=read(base/tag/'metrics.json')
                manifest=read(base/tag/'report'/'analysis-manifest.json')
                ref=section['runs'][tag]
                inputs=manifest['inputs']
                assert inputs['compileCommands']==expected_db and inputs['buildProfile']==expected_profile
                assert len(manifest['units'])==n and all(u['language']=='cpp' and u['frontend']['actual']=='native' for u in manifest['units'])
                assert item['phase_timings']==read(base/tag/'report'/'phase-timings.json')
                assert item['expected_revision']=={'A':'b29dc6f','B':'eceaf8f'}[side]
                assert item['tu']['total']==n and item['command'][-4:-2]==['--callgraphOnly','--dumpAllCG']
                assert item['command'][item['command'].index('--workerCount')+1]=='2'
                assert '--cacheDir' not in item['command'] and '--leanGraph' not in item['command']
                stamps.append((base/tag/'metrics.json').stat().st_mtime_ns)
                p=item['phase_timings']
                row=dict(target=name,pair=i,order=order,position=seq+1,version=side,commit=item['expected_revision'],wall_s=item['elapsed_s'],peak_tree_MiB=item['peak_rss_mib'],samples=item['samples'],sample_errors=item['sample_errors'],max_procs=item['max_processes'],exit_code=item['exit'],status=item['manifest_status'],native=n,partial_TUs=item['tu']['by_status'].get('partial',0),nodes=item['graph']['nodes'],edges=item['graph']['edges'],diagnostics=sum(ref['diagnostic_codes'].values()),**{k:p[k] for k in ('totalMs','preprocessMs','uastConversionMs','workerWallMs','callgraphBuildMs')},output_bytes=sum(f.stat().st_size for f in (base/tag/'report').rglob('*') if f.is_file()),graph_sha256=ref['graph_sha256'],rules_sha256=inputs['ruleConfig'],database_sha256=expected_db,profile_sha256=expected_profile)
                rows.append(row)
                bytag[tag]=row
            a,b=[bytag[f'{i:02}{s}'] for s in 'AB']
            pairs.append(dict(target=name,pair=i,order=order,A_seconds=a['wall_s'],B_seconds=b['wall_s'],saved_ms=(a['wall_s']-b['wall_s'])*1000,A_MiB=a['peak_tree_MiB'],B_MiB=b['peak_tree_MiB'],graph_equal=a['graph_sha256']==b['graph_sha256'],all_checks=section['paired']['checks'][i-1]['ok']))
        summary[name]={}
        for k in ('wall_s','peak_tree_MiB','totalMs','preprocessMs','uastConversionMs','workerWallMs','callgraphBuildMs','output_bytes'):
            st=stats(*[[bytag[f'{i:02}{s}'][k] for i in range(1,11)] for s in 'AB'])
            summary[name][k]=st
            table.append(dict(target=name,metric=k,**st))
            print(name,k,' '.join(f'{q}={round(v,4) if isinstance(v,float) else v}' for q,v in st.items()))
    print('Original file write times agree with AB/BA:',stamps==sorted(stamps))
    assert len(rows)==40 and len({r['rules_sha256'] for r in rows})==1
    save_csv(HERE/'runs.csv',rows)
    save_csv(HERE/'pairs.csv',pairs)
    save_csv(HERE/'statistics.csv',table)
    (HERE/'statistics.json').write_text(json.dumps(summary,indent=2)+'\n')
if __name__=='__main__':main()
