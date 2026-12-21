"""Cross-check header definitions against the release receipts. The Jolt trial stays separate."""
import argparse
from collections import Counter, defaultdict
from compression import zstd
import json
from pathlib import Path

from scope import HERE, FINAL, verify, obj, sha, digest, sig
from capture import BUNDLE, Pack, open_archive
from audit_projects import compressed
from read_headers import actual, command, read_header
from results import ORDER, table, DEST

REPEATED=('libxmp','sndfile','hdf5')
HEADERS=BUNDLE.with_name('headers.tar.xz')


def variant(name):
    if name in REPEATED:return name+'-repeat'
    if name=='jolt':return 'jolt-compat'
    return name


def pack(work,bundle,output):
    if output.exists():
        raise FileExistsError(output)
    box=work/'body-check'
    bank=Pack()
    bank.dump('baseline.json',dict(archive=digest(bundle),engine=FINAL))
    bank.add('reader.json',box/'reader.json')
    for n in ORDER:
        label=variant(n)
        for tag in (label,n+'-markers'):
            file=box/(tag+'.json.zst')
            bank.add(file.name,file)
        if n in REPEATED:
            for f in ('export.json','manifest.json','export.log'):
                bank.add(n+'/'+f,box/label/f)
        scope=obj(work/'receipts'/n/'scope.json')
        assert all(digest(Path(scope['root'])/path)==val for path,val in scope['files'].items())
        # Preserve just the offsets and the original line coordinates of the checked braces.
        indexes={}
        for item in compressed(box/(label+'.json.zst')).values():
            for path,line,a,b,fn in item['clang']:
                indexes.setdefault(path,set()).add((a,b,line))
        proof={}
        for path,items in indexes.items():
            raw,lines=read_header(Path(scope['root'])/path)
            assert sha(raw)==scope['files'][path]
            pairs=[]
            for a,b,line in sorted(items):
                assert raw[a:a+1]==b'{' and raw[b:b+1]==b'}'
                start=lines[line-2]+1 if line>1 else 0
                end=lines[line-1] if line<=len(lines) else len(raw)
                assert start<=a<end
                pairs.append([a,b,line,start,end])
            proof[path]=dict(sha=scope['files'][path],pairs=pairs)
        bank.add(n+'/braces.json.zst',zstd.compress(json.dumps(proof,sort_keys=True).encode(),level=9))
    bank.save(output)


def line_class(intervals,point):
    f,line,fn=point
    values={code for a,b,code in intervals[f] if a<=line<=b}
    if not values:return 'noMapping'
    if values=={'system'}:return 'system'
    if 'system' in values:return 'mixed'
    return 'local'


def classify(raw,intervals):
    expected={(f,line,name) for f,line,a,b,name in raw['clang']}
    observed=set(map(tuple,raw['uast']))
    all_lines={(f,line) for f,line,_ in observed}
    files={f for f,_ in all_lines}
    flags=defaultdict(list)
    for file,a,b,code in intervals:
        flags[file].append((a,b,code))
    for key in sorted(expected):
        file,line,name=key
        if key in observed:outcome='found'
        elif (file,line) in all_lines:outcome='nameDifference'
        elif file in files:outcome='missingLine'
        else:outcome='noNamedBodiesInHeader'
        yield key,outcome,line_class(flags,key)


def source_lines(records):
    """Each physical brace line is a single group, even across template instantiations."""
    groups=defaultdict(list)
    for (path,line,fn),category,marker in records:
        groups[path,line].append((fn,category,marker))
    for point,items in sorted(groups.items()):
        markers={mark for _,_,mark in items}
        assert len(markers)==1
        categories={kind for _,kind,_ in items}
        # A match requires a name shared by Clang and UAST, even on lines with multiple definitions.
        seen='found' in categories
        yield point,seen,markers.pop(),sorted(f for f,_,_ in items)


def check_repeat(name,extra,base,rows,commands):
    before=obj(base/'export.json')
    after=obj(extra/name/'export.json')
    assert after['exit']==before['exit']==0 and after['engine']==before['engine']==FINAL
    assert after['scope']==before['scope'] and after['command'][:-1]==before['command'][:-1]
    assert after['command'][-1]==before['command'][-1]+'-repeat'
    again=obj(extra/name/'manifest.json')
    assert len(commands)==again['total']==again['completed']==len(again['results'])
    assert set(commands)==set(after['outputs'])=={r['entryId'] for r in again['results']}
    for row in again['results']:
        prev=rows[row['entryId']]
        for k in ('sourceFile','status','diagnostics','conversionDiagnostics','exitCode','language','output'):
            assert row[k]==prev[k]
    return after['outputs']


def checked_inputs(name,root,bank,extra):
    base=bank/name
    meta,commands=verify(base)
    headers=set(meta['files'])-set(meta['lines'])
    assert Path(meta['root'])==root
    box=base/'compat' if name=='jolt' else base
    rows={r['entryId']:r for r in obj(box/'manifest.json')['results']}
    old=obj(box/'check-trees.json')
    files=check_repeat(name,extra,base,rows,commands) if name in REPEATED else obj(box/'export.json')['outputs']
    data=compressed(extra/(variant(name)+'.json.zst'))
    mapping=compressed(extra/(name+'-markers.json.zst'))
    assert mapping['decoder']==digest(HERE/'marker_rows.cjs')
    assert mapping['version']==FINAL and mapping['scope']==digest(base/'scope.json')
    assert set(data)==set(mapping['entries'])==set(commands)==set(rows)==set(old)==set(files)
    proof=compressed(extra/name/'braces.json.zst')
    positions=set()
    for f,receipt in proof.items():
        assert f in headers and receipt['sha']==meta['files'][f]
        for a,b,line,start,end in receipt['pairs']:
            assert 0<=start<=a<end and b>a and line>=1
            positions.add((f,line,a,b))
    seen=set()
    reader=obj(extra/'reader.json')
    for key,r in data.items():
        entry=commands[key]
        assert r['tree']==files[key][1] and r['binary']==reader['binary']
        if name in REPEATED:assert r['normalized']==old[key]['normal']
        else:assert r['tree']==old[key]['rawSHA']
        assert r['log']['command']==sig(command(entry)) and r['log']['compiler']==r['log']['reader']==0
        lines=mapping['entries'][key]
        assert lines['entryId']==key and len(lines['expanded'])==64
        language='c' if entry['file'].endswith('.c') else 'c++'
        assert lines['args']==[*entry['arguments'][1:-4],'-x',language]
        for f,a,b,code in lines['intervals']:
            assert f in headers and a<=b and code in ('system','local-warning','local')
        assert r['clang']==[list(z) for z in sorted(set(map(tuple,r['clang'])))]
        assert r['uast']==[list(z) for z in sorted(set(map(tuple,r['uast'])))]
        for f,line,a,b,fn in r['clang']:
            assert fn and (f,line,a,b) in positions
            seen.add((f,line,a,b))
        assert all(f in headers and line>0 and fn for f,line,fn in r['uast'])
        yield rows[key],r,lines['intervals']
    assert seen==positions
    for section in ('anchor','focus'):
        folder=base/section
        if not (folder/'facts.json').exists():continue
        k=obj(folder/'facts.json')['unit']
        saved=compressed(folder/'batch.json.zst')
        assert actual(saved,root,headers)==list(map(tuple,data[k]['uast']))


def summarize(name,bank,extra):
    root=Path(obj(bank/name/'scope.json')['root'])
    run='trial' if name=='jolt' else 'base'
    by_site=defaultdict(Counter)
    examples={}
    frequencies=Counter()
    units=[]
    by_line=defaultdict(Counter)
    names=defaultdict(set)
    witnesses={}
    for row,raw,flags in checked_inputs(name,root,bank,extra):
        path=str(Path(row['sourceFile']).relative_to(root))
        outcomes=Counter()
        groups=Counter()
        records=list(classify(raw,flags))
        for point,category,marker in records:
            by_site[point][category]+=1
            outcomes[category]+=1
            groups[(category,marker)]+=1
            frequencies[(category,marker)]+=1
            if category!='found':
                examples.setdefault(point,path)
                by_site[point]['miss_'+marker]+=1
        line_counts=Counter()
        for point,seen,flag,spelling in source_lines(records):
            by_line[point]['expected']+=1
            by_line[point]['found']+=seen
            line_counts['expected']+=1
            line_counts['found']+=seen
            if not seen and flag=='system':
                line_counts['missingInSystem']+=1
                by_line[point]['missingInSystem']+=1
            names[point].update(spelling)
            witnesses.setdefault((point,seen),path)
        found=outcomes['found']
        total=outcomes.total()
        assert total==len({(f,l,n) for f,l,a,b,n in raw['clang']})
        units.append(dict(run=run,project=name,entryId=row['entryId'],file=path,language=row['language'],
            status=row['status'],expected=total,found=found,missed=total-found,
            missingInSystem=sum(n for (k,m),n in groups.items() if m=='system' and k!='found'),
            sameLineOtherName=outcomes['nameDifference'],withoutNamedBody=outcomes['noNamedBodiesInHeader'],
            lineGroups=line_counts['expected'],lineMatches=line_counts['found'],
            lineMisses=line_counts['expected']-line_counts['found'],lineMissesInSystem=line_counts['missingInSystem']))
    sites=[]
    for (f,line,fn),counts in sorted(by_site.items()):
        lost=sum(counts[k] for k in ('missingLine','nameDifference','noNamedBodiesInHeader'))
        assert lost==sum(v for k,v in counts.items() if k.startswith('miss_'))
        sites.append(dict(run=run,project=name,header=f,line=line,name=fn,expected=counts['found']+lost,
                          found=counts['found'],missed=lost,missingInSystem=counts['miss_system'],
                          sameLineOtherName=counts['nameDifference'],example=examples.get((f,line,fn),'')))
    fields=('expected','found','missed','missingInSystem','sameLineOtherName')
    totals={k:sum(x[k] for x in units) for k in fields}
    assert all(totals[k]==sum(x[k] for x in sites) for k in fields)
    assert totals['found']+totals['missed']==totals['expected']
    summary=dict(**totals,units=len(units),tested=sum(u['expected']>0 for u in units),
        affected=sum(u['missed']>0 for u in units),
        silent=sum(u['missed']>0 and u['status']=='no_syntax_errors' for u in units),
        headers=len({s['header'] for s in sites}),affectedHeaders=len({s['header'] for s in sites if s['missed']}),
        distinct=len(sites),always=sum(not s['missed'] for s in sites),never=sum(not s['found'] for s in sites),
        sometimes=sum(bool(s['found'] and s['missed']) for s in sites),
        categories={k+'/'+m:num for (k,m),num in sorted(frequencies.items())})
    assert summary['distinct']==summary['always']+summary['sometimes']+summary['never']
    lines=[]
    for point,v in sorted(by_line.items()):
        lines.append(dict(run=run,project=name,header=point[0],line=point[1],names=sorted(names[point]),
            expected=v['expected'],found=v['found'],missed=v['expected']-v['found'],
            missingInSystem=v['missingInSystem'],hitExample=witnesses.get((point,True),''),
            missExample=witnesses.get((point,False),'')))
    lhs={k:sum(x[k] for x in lines) for k in ('expected','found','missed','missingInSystem')}
    assert list(lhs.values())==[sum(u[k] for u in units) for k in
                               ('lineGroups','lineMatches','lineMisses','lineMissesInSystem')]
    summary['lines']=dict(**lhs,distinct=len(lines),always=sum(not s['missed'] for s in lines),
        never=sum(not s['found'] for s in lines),sometimes=sum(bool(s['found'] and s['missed']) for s in lines),
        affectedHeaders=len({s['header'] for s in lines if s['missed']}),
        affected=sum(u['lineMisses']>0 for u in units),
        silent=sum(u['lineMisses']>0 and u['status']=='no_syntax_errors' for u in units))
    assert len(lines)==sum(summary['lines'][k] for k in ('always','sometimes','never'))
    return summary,units,sites,lines


def report(bundle,archive,folder,write):
    bank=open_archive(bundle)
    extra=open_archive(archive)
    assert obj(extra/'baseline.json')==dict(archive=digest(bundle),engine=FINAL)
    reader=obj(extra/'reader.json')
    assert reader['source']==digest(HERE/'header_bodies.cpp')
    assert reader['includes']==obj(bank/'reader.json')['includes']
    full={'archive':digest(archive),'measurements':digest(bundle),'projects':{}}
    units=[]
    sites=[]
    lines=[]
    for name in ORDER:
        summary,rows,keys,groups=summarize(name,bank,extra)
        if name=='jolt':full['trial']=summary
        else:full['projects'][name]=summary
        units.extend(rows)
        sites.extend(keys)
        lines.extend(groups)
        print(name,summary['lines'],flush=True)
    outputs={'headers.json':json.dumps(full,indent=2,ensure_ascii=False)+'\n','header-units.csv':table(units),
             'header-lines.csv':table(lines),
             'header-gaps.csv':table([s for s in sites if s['missed']])}
    for n,content in outputs.items():
        if write:(folder/n).write_bytes(content.encode())
        else:assert (folder/n).read_bytes()==content.encode(),n


if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run',type=Path,help='read and write a separate run directory')
    p.add_argument('--pack',action='store_true',help='archive measurements in the separate run directory')
    p.add_argument('--write',action='store_true')
    a=p.parse_args()
    bundle=a.run/BUNDLE.name if a.run else BUNDLE
    archive=a.run/HEADERS.name if a.run else HEADERS
    if a.pack:
        if not a.run:p.error('--pack needs a new --run directory')
        pack(a.run.resolve(),bundle,archive)
    report(bundle,archive,a.run or DEST,a.write)
