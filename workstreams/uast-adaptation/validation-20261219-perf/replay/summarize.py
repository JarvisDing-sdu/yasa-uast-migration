"""Recompute the paired CLI measurements. Medians must not include failed attempts."""
from pathlib import Path
import json
import os
from statistics import median

if not __debug__:
    raise RuntimeError("Run with assertions enabled")

def summarize(get):
    settings=get('inputs.json')
    versions=['base','candidate']
    assert settings['pairs']==[versions,versions[::-1]]*2 and settings['workers']==4
    assert len(set(settings['projects']))==len(settings['projects'])==10
    pairs={}
    all_runs=[]
    for project in settings['projects']:
        data={v:[] for v in versions}
        ids=None
        db=None
        for pair,order in enumerate(settings['pairs'],1):
            for slot,edition in enumerate(order,1):
                r=get(f'{project}-{pair}-{slot}-{edition}.json')
                assert [r[k] for k in ['project','pair','slot','edition']]==[project,pair,slot,edition]
                assert r['count']==len(r['records'])
                assert r['different']==sum(1 for row in r['records'].values() if not row['exact'])
                for row in r['records'].values():
                    if row['exact']:
                        continue
                    left,right=row.get('separateIDs',row['ordered'])
                    if left!=right:
                        first,second=row['additionalIdentity']
                        assert first['counts']==second['counts'] and first['digest']==second['digest']
                assert all(r[key]>0 for key in ('wall','user','system','maxrss_kib'))
                assert r['totals'].get('dumpMetadataUnits',0)==(r['count'] if edition=='candidate' else 0)
                if ids is None:
                    ids=set(r['records'])
                    db=r['db_sha256']
                assert ids==set(r['records']) and r['db_sha256']==db
                data[edition].append(r)
                all_runs.append(r)
        row={'entries':len(ids)}
        for edition,trials in data.items():
            assert len({(r['partial'],r['diagnostics']) for r in trials})==1
            vals=dict(wall_s=[r['wall'] for r in trials],
                      cpu_s=[round(r['user']+r['system'],3) for r in trials],
                      maxrss_kib=[r['maxrss_kib'] for r in trials],
                      pch_units=[r['totals'].get('expandedPchUnits',0) for r in trials],
                      bytes=[sum(rec['bytes'] for rec in r['records'].values()) for r in trials])
            kinds={k for r in trials for k in r['totals']}
            row[edition]=dict(samples=vals,medians={k:median(series) for k,series in vals.items()},
                diagnostics=trials[0]['diagnostics'],partial=trials[0]['partial'],
                different=sum(r['different'] for r in trials),
                times_ms_or_counts={k:median([r['totals'].get(k,0) for r in trials]) for k in sorted(kinds)})
        bat=[x['wall'] for x in data['base']]
        new=[x['wall'] for x in data['candidate']]
        row.update(speedup=median(bat)/median(new),saved_pct=100*(1-median(new)/median(bat)),
                   wins=sum(x<y for x,y in zip(new,bat)))
        pairs[project]=row
    assert len(all_runs)==80
    tot={k:sum(row[k]['medians']['wall_s'] for row in pairs.values()) for k in versions}
    group={}
    for k in versions:
        group[k]=dict(median_sums={name:round(sum(row[k]['medians'][name] for row in pairs.values()),5)
             for name in ('wall_s','cpu_s','bytes','pch_units')},
             wall_pairs=[round(sum(row[k]['samples']['wall_s'][i] for row in pairs.values()),4) for i in range(4)],
             largest_maxrss_kib=max(max(row[k]['samples']['maxrss_kib']) for row in pairs.values()),
             differing_hashes=sum(row[k]['different'] for row in pairs.values()),
             stage_median_sums={name:sum(row[k]['times_ms_or_counts'].get(name,0) for row in pairs.values())
               for name in sorted({s for row in pairs.values() for s in row[k]['times_ms_or_counts']})})
    return dict(projects=pairs,editions=group,commands=len(all_runs),
                entries=sum(r['count'] for r in all_runs), speedup=tot['base']/tot['candidate'],
                saved_pct=100*(1-tot['candidate']/tot['base']),pairs_won=sum(row['wins'] for row in pairs.values()))

if __name__=='__main__':
    dest=Path(os.environ['D'])/'formal'
    assert not list(dest.glob('*.failed.json'))
    result=summarize(lambda p: json.loads((dest/p).read_bytes()))
    (dest/'summary.json').write_text(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
    for name,row in result['projects'].items():
        print(name,*(round(row[k]['medians']['wall_s'],3) for k in ['base','candidate']),
              f"{row['speedup']:.3f}x",row['wins'])
    print(result['commands'],result['entries'],result['saved_pct'],result['pairs_won'])
