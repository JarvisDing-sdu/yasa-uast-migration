"""Verify the saved runs, recompute the public tables, and keep the comparison separate."""
import argparse
from collections import Counter
import csv, io, json
from pathlib import Path
from scope import HERE, PLAN, PROJECTS, obj, digest
from capture import BUNDLE, open_archive
from audit_projects import check_one, engine_versions
from audit_values import check_library, check_controls
from census import KEYS

DEST=HERE.parent
ORDER=['libxmp','sndfile','hdf5','openal','assimp','jolt']
TITLES={'libxmp':'libxmp','sndfile':'libsndfile','hdf5':'HDF5','openal':'OpenAL Soft','assimp':'Assimp','jolt':'Jolt Physics'}


def aggregate(entries,observations):
    ready=[r for r in entries if r['status']!='failed']
    statuses=Counter(r['status'] for r in entries)
    assert len(ready)==statuses['no_syntax_errors']+statuses['partial_conversion']
    positions={key:[sum(r[key+'_found'] for r in ready),sum(r[key+'_ref'] for r in ready)] for key in KEYS}
    kinds=Counter()
    for r in ready:kinds.update(r['categories'])
    exact=Counter(r['status'] for r in observations)
    cases={(r['project'],r['case']) for r in observations}
    bad={(r['project'],r['case']) for r in observations if r['status']!='exact'}
    comparisons=Counter(r['comparison'] for r in ready)
    slots={slot:dict(Counter(r['status'] for r in observations if r['slot']==slot))
           for slot in ('changed','unchanged','other')}
    return dict(selected=len(entries),lines=sum(r['lines'] for r in entries),exported=len(ready),clean=statuses['no_syntax_errors'],
        failed=statuses['failed'],partial=statuses['partial_conversion'],syntax=sum(r['syntax'] for r in ready),
        warnings=sum(r['warnings'] for r in ready),diagnostics=kinds.total(),categories=dict(kinds.most_common()),
        strictMatch=comparisons['same'],differences=dict(comparisons),found=sum(r['found'] for r in ready),
        reference=sum(r['reference'] for r in ready),checkedUnits=sum(r['reference']>0 for r in ready),
        positions=positions,programs=len(cases),programsMatched=len(cases-bad),readings=len(observations),values=dict(exact),slots=slots)


def generate(bank,deep,bundle=BUNDLE):
    versions=engine_versions(bank)
    data=[]
    obs=[]
    details={}
    for n in ORDER:
        rows,extra=check_one(bank,versions,n)
        data.extend(rows)
        details[n]=extra
        obs.extend(check_library(bank,n,deep))
        print(n,len(rows),'entries verified',flush=True)
    trial,details['trial']=check_one(bank,versions,'jolt',True)
    assert {r['entryId'] for r in trial}=={r['entryId'] for r in data if r['project']=='jolt'}
    controls=check_controls(bank,deep)
    primary=[r for r in obs if r['run']=='base']
    option=[r for r in obs if r['run']=='trial']
    summary=dict(versions=versions,archive=digest(bundle),sources=PROJECTS,environment=obj(bank/'libxmp/build.json')['versions'],
        total=aggregate(data,primary),
        languages={language:aggregate([r for r in data if r['language']==language],[r for r in primary if r['language']==language])
                   for language in ('c','cpp')},
        projects={name:aggregate([r for r in data if r['project']==name],[r for r in primary if r['project']==name])
                  for name in ORDER},trial=aggregate(trial,option),details=details,
        controls=dict(programs=len(controls),same=sum(t['auto']==t['off'] for t in controls),
            points=sum(len(t['expected']) for t in controls),scores=dict(Counter(x for r in controls for x in r['autoStatus']))))
    for row in data+trial:
        if 'categories' in row:row['categories']=json.dumps(row['categories'],sort_keys=True,separators=(',',':'))
    for r in obs:
        if r['observed'] is None:r['observed']='unknown'
        elif len(r['observed'])==1:r['observed']=r['observed'][0]
        else:r['observed']=json.dumps(r['observed'])
    return summary,data+trial,obs,controls


def table(records):
    fields=list(dict.fromkeys(k for row in records for k in row))
    output=io.StringIO(newline='')
    writer=csv.DictWriter(output,fieldnames=fields,lineterminator='\n')
    writer.writeheader()
    for r in records:
        writer.writerow({k:json.dumps(v,separators=(',',':')) if isinstance(v,(list,dict)) else v for k,v in r.items()})
    return output.getvalue()


def report(deep,write,bundle=BUNDLE,directory=DEST):
    s,units,values,controls=generate(open_archive(bundle),deep,bundle)
    files={'summary.json':json.dumps(s,ensure_ascii=False,indent=2)+'\n','units.csv':table(units),
           'values.csv':table(values),'controls.csv':table(controls)}
    for file,content in files.items():
        target=directory/file
        if write:
            target.write_bytes(content.encode())
        else:
            assert target.read_bytes()==content.encode(),file
    print('Current version only',s['total']['exported'],'/',s['total']['selected'],'units,',
        s['total']['found'],'/',s['total']['reference'],'source groups,',s['total']['values'])
    print('Independent Jolt trial',s['trial']['exported'],'/',s['trial']['selected'],s['trial']['values'])
    print('Controls',s['controls'])


if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--write',action='store_true',help='replace the four public result files')
    ap.add_argument('--quick',action='store_true',help='skip re-canonicalizing individual analysis trees')
    ap.add_argument('--run',type=Path,help='use a separate run directory for evidence and tables')
    args=ap.parse_args()
    if args.run:
        folder=args.run.resolve()
        report(not args.quick,args.write,folder/BUNDLE.name,folder)
    else:
        report(not args.quick,args.write)
