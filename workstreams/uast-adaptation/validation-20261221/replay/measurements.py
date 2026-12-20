"""Join by program and original source line. A blank cell and an unresolved observation are distinct."""
from collections import Counter
from io import StringIO
from pathlib import Path
import csv

from readback import here, obj
from receipts import open_archive
import check_values
import current
import glib_transfer
import qualify
import raster_check
import sensitivity
import snapshots

versions=list(snapshots.VERSIONS)
shared=['group','name','language','line','index','initial','expected','system_initializers']


def join(panels):
    output={}
    cases={}
    for rows,examples,_,revision in panels:
        assert len(rows)==len(examples)*6
        seen=set()
        for row in rows:
            name=row['name']
            key=(name,row['line'])
            assert key not in seen
            seen.add(key)
            case=examples[name]
            assert case['group']==row['group'] and case['language']==row['language']
            assert cases.setdefault(name,case)==case
            assert sum(case['diagnostics'].values())==row['after_diagnostics']
            identity={k:row[k] for k in shared}
            merged=output.setdefault(key,identity.copy())
            assert all(merged[k]==identity[k] for k in identity)
            def add(k,v):
                assert merged.setdefault(k,v)==v,(name,k,v,merged[k])
            add(row['comparison'],row['before'])
            add(row['comparison']+'_diagnostics',row['before_diagnostics'])
            add(revision,row['after'])
            add(revision+'_diagnostics',row['after_diagnostics'])
            if 'r10' in row:
                add('r10',row['r10'])
                # R10→11 has equal diagnostics, or a separately recorded
                # R10 value at the exact same observation site.
                add('r10_diagnostics',row['after_diagnostics'] if row['comparison']=='r9' else row['before_diagnostics'])
    assert len(cases)==152 and len(output)==912
    assert len({(r['name'],r['index']) for r in output.values()})==912
    totals={}
    for i,rev in enumerate(versions):
        for r in output.values():
            assert (rev in r)==(rev+'_diagnostics' in r)
            if rev in r:
                assert all(v in r for v in versions[i:])
                assert type(r[rev]) is int or r[rev] is None
        eligible=[r for r in output.values() if rev in r]
        key=lambda r:r['name']
        bad=set(map(key,(r for r in eligible if r[rev]!=r['expected'])))
        partial=set(map(key,(r for r in eligible if r[rev+'_diagnostics'])))
        totals[rev]=dict(programs=len(eligible)//6,sites=len(eligible),unknown=sum(r[rev] is None for r in eligible),
            exact=sum(r[rev]==r['expected'] for r in eligible),wrong_programs=len(bad),partial_programs=len(partial),
            complete_but_wrong=len(bad-partial),partial_but_exact=len(partial-bad))
    assert [totals[k]['programs'] for k in versions]==[36,104,136,152,152]
    order={group:index for index,group in enumerate(qualify.panels)}
    return sorted(output.values(),key=lambda r:(order[r['group']],r['name'],r['line'])),cases,totals


def table(rows,columns):
    f=StringIO()
    writer=csv.writer(f,lineterminator='\n')
    writer.writerow(columns)
    for r in rows:
        writer.writerow(['' if k not in r else 'unknown' if r[k] is None else r[k] for k in columns])
    return f.getvalue()


def readings():
    older,main,supplement,last=map(snapshots.folder,versions[1:])
    a=open_archive(older/'cases.tar.xz')
    b=open_archive(main/'cases.tar.xz')
    g=open_archive(main/'transfer.tar.xz')
    c=open_archive(supplement/'cases.tar.xz')
    d=open_archive(supplement/'raster.tar.xz')
    e=open_archive(last/'cases.tar.xz')
    panels=[(*check_values.observed(a,b),'r11'), (*glib_transfer.score(g),'r11'),
            (*current.score(b,g,c),'r12'), (*raster_check.score(d),'r12'), (*qualify.score(c,d,e),'r13')]
    rows,cases,totals=join(panels)
    stats={key:panel[2] for key,panel in zip(['first84','glib','first120','raster','final152'],panels,strict=True)}
    stats['coverage_by_revision']=totals
    stats['scorer_checks']=sensitivity.run(e,c,g,open_archive(supplement/'trees.tar.xz'))
    return rows,cases,stats


def site_table(rows):
    return table(rows,[*shared,*versions,*[v+'_diagnostics' for v in versions]])


def diagnostics(folder):
    bank=open_archive(folder/'projects.tar.xz')
    units=Counter()
    occurrences=Counter()
    seen=set()
    rows=[]
    for name in sorted(bank.bank):
        if not name.startswith('refs12') or not name.endswith('/manifest.json'):continue
        _,project,_=name.split('/')
        for item in obj(bank/name)['results']:
            key=project,item['entryId']
            assert key not in seen
            seen.add(key)
            gap=item['conversionDiagnostics']
            assert all(type(v) is int and v>0 for v in gap.values())
            units.update(list(gap))
            occurrences.update(gap)
            parts=Path(item['sourceFile']).parts
            row=dict(project=project,unit=key[1],language=item['language'],file='/'.join(parts[3:]),
                     status=item['status'],syntax=item['diagnostics'],frontend=item['frontend']['actual'],
                     conversions=sum(gap.values()),**gap)
            rows.append(row)
    assert len(seen)==472 and sum(occurrences.values())==19727 and len(occurrences)==15
    by_kind={k:dict(units=units[k],occurrences=n) for k,n in occurrences.most_common()}
    columns=['project','unit','language','file','status','frontend','syntax','conversions',*by_kind]
    return by_kind,table([{**dict.fromkeys(by_kind,0),**r} for r in rows],columns)
