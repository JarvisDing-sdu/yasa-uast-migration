"""Cross-check the later rounds from their historical receipts. No AST reconstruction."""
from collections import Counter
import re


def pairs(load, records, run, p):
    prefix='review/'+run+'-'
    rows,sums=records[run,p]
    def get(k):return load(prefix+k+'-'+p+'.json')
    data=get('single')
    results={r['entry']:r for r in data['results']}
    assert len(rows)==len(results)==len(data['results'])==data['total']
    assert set(rows)==set(results)
    for k,entry in results.items():
        assert entry['bulk']==sums[k]['sha256']
        assert re.fullmatch('[0-9a-f]{64}',entry['single'])
        assert entry['equal']==(entry['bulk']==entry['single'])
        assert entry['diagnostics']==rows[k]['conversionDiagnostics']
        assert rows[k]['sourceFile'].endswith('/'+entry['file'])
        assert entry['pch']==rows[k]['timings'].get('expandedPchUnits',0)
    raw={k for k,v in results.items() if not v['equal']}
    order={v['entry']:v for v in get('order')}
    identity={v['entry']:v for v in get('identity')}
    checks={v['entry']:v for v in get('structure')}
    assert raw==set(checks)==set(order)
    assert len(raw)==data['diff']
    unresolved=set(raw)
    for k,rec in checks.items():
        assert all(rec[f]==results[k][f] for f in ('file','bulk','single'))
        if rec['match']:
            x,y=rec['proof']
            assert re.fullmatch('[0-9a-f]{64}',x['hash']) and x['hash']==y['hash']
            assert all(x[t]==y[t] for t in ('roles','occurrences','idCount'))
            assert all(re.search('(Literal|Expr|Stmt|Operator)$',t) for t in x['occurrences'])
            assert not rec['changes']
            unresolved.remove(k)
        elif order[k]['equal']:
            assert order[k]['bulk']==order[k]['single']
            unresolved.remove(k)
        elif identity.get(k,{}).get('originalOrderAndHashes'):
            a,b=identity[k]['proof']
            assert a['digest']==b['digest']
            unresolved.remove(k)
    return len(raw),len(unresolved)


def check_deltas(records, report):
    p=report['project']
    _,old=records[report['before'],p]
    _,new=records[report['after'],p]
    assert len(old)==len(new)==report['units'] and set(old)==set(new)
    assert {k for k in old if old[k]['sha256']!=new[k]['sha256']}==set(report['changes'])
    for k,row in report['changes'].items():
        assert row['from']==old[k]['sha256'] and row['to']==new[k]['sha256']
        yield row


def check_quality(load,records,result,verify_single,reviewed):
    stages=('quality','qualitydev','qualityextra')
    selected={}
    distribution=Counter()
    differences=changed=0
    for stage in stages:
        assert result['snapshots'][stage]=='quality.patch'
        reports=load(f'review/{stage}-witness.json')
        assert {p['project'] for p in reports}==set(result['rounds'][stage])
        for r in reports:
            project=r['project']
            assert r['after']==stage and project not in selected
            selected[project]=stage
            differences+=verify_single(load,stage,project,*records[stage,project])
            for change in check_deltas(records,r):
                distribution.update(e[0] for e in change['events'])
                changed+=1
    assert len(selected)==22 and differences==46 and changed==132
    assert distribution==dict(attributed=452,extent=148,snapshot=2,coroutine=2,supplement=1)
    print('22-project common snapshot, matched events',reviewed(load,records,selected,True))
    rejected=load('rejected/unseen/zng/manifest.json')
    assert Counter(r['exitCode'] for r in rejected['results'])=={0:35,2:13}
    assert {r['entryId'] for r in rejected['results']}==set(records['options','zng'][0])
    for run,p in [('options','zng'),('unseen','imath'),('element','spatial'),('element','zxing')]:
        verify_single(load,run,p,*records[run,p])
    count=0
    for p,n in (('zxing',32),('spatial',9),('geos',438)):
        report=load(f'review/element-{p}-sites.json')
        assert report['after']=='element'
        writes=0
        for r in check_deltas(records,report):
            assert r['writes']==r['diagnosticDecrease']
            count+=len(r['events'])
            writes+=r['writes']
        assert writes==n,(p,writes)
    assert count==1218
    for run in ('fargeo','element','ordered'):
        assert pairs(load,records,run,'geos')==((4,0) if run=='ordered' else (6,3))
    for r in ('unseen','ordered','ctoronly','pragma','operators','instances','links','traits','location','folds'):
        diff=pairs(load,records,r,'capnp')
        assert diff==(3 if r in ('unseen','ordered','ctoronly') else 26,
                      {'pragma':26,'operators':26,'instances':1}.get(r,0)),(r,diff)
    print('Held-out first-run failures retained, secondary comparisons checked')
    headers=load('review/instances-header-effects.json')
    assert sum(headers['metrics']['objects'].values())==48
    assert headers['metrics']['after']['FunctionDefinition']==43211
    links=load('review/links-methods.json')
    for stage,want in [('instances',1),('links',0)]:
        assert set(links[stage])==set(records[stage,'capnp'][0])
        assert sum(r['bulk']!=r['single'] for r in links[stage].values())==want
    sites=load('review/locations-traits.json')
    counts=Counter()
    for key,row in sites['changes'].items():
        assert row['digests']==[records[s,'capnp'][1][key]['sha256'] for s in ('links','traits','location')]
        for e in row['entries']:
            assert e['kind']=='Literal'
            if 'source' in e:assert not e['declaration']
            counts[e.get('source','trait-'+str(e['value']).lower())]+=1
    assert counts=={'trait-true':184,'trait-false':142,'file':108,'function':108,'line':108}
    assert all(v==sites['totals'][k] for k,v in counts.items())
    pattern=load('review/folds-patterns.json')
    calls=Counter()
    for key,row in pattern['proof'].items():
        assert row['hashes']==[records[s,'capnp'][1][key]['sha256'] for s in ('location','folds')]
        assert [e['site'][1] for e in row['items']]==[855,861]
        for e in row['items']:calls.update(e['calls'])
    assert calls==pattern['tally']=={'fwd':87,'add':87}
    assert pairs(load,records,'checkedvector','zxing')[1]==0
    checked=load('review/checkedvector-checked-vector.json')
    assert len(checked)==47
    for key,row in checked.items():
        assert row['digests']==[records[s,'zxing'][1][key]['sha256'] for s in ('element','checkedvector')]
        x,=row['entries']
        assert x['site'][1]==84 and x['storage']==[['_bits','<std::vector.elements>',0]]*2
    print('Verified 650 recovered literals, 58 fold patterns and 47 repeated vector writes')



def local_counts(load,records,run,p,expected_diff=0):
    """Recreate both multisets from the Clang side and the saved exceptions."""
    import hashlib,json
    def signature(counts):
        return hashlib.sha256(json.dumps(sorted(counts.items()),separators=(',',':')).encode()).hexdigest()
    def change(rows):
        return Counter({tuple(event):count for event,count in rows})
    rows,_=records[run,p]
    references=load(f'locals/reference-{p}.json')
    checks=load(f'locals/{run}-{p}.json')
    packed=load(f'{run}/{p}/packed.json')
    assert set(references)==set(checks)=={k for k,v in rows.items() if v['language']=='c'}
    counts=Counter(inputs=len(checks))
    for k,r in checks.items():
        original=references[k]
        assert r['source']==original['source'] and r['compiler']==original['digest']
        assert r['raw']==packed[k]['sha256']
        assert r['functions']==len(original['records']) and rows[k]['sourceFile'].endswith('/'+r['file'])
        items=[(fn,*e) for fn,rr in original['records'].items() for e in rr]
        want=Counter(e for e in items if e[1]!='external')
        assert len(items)-sum(want.values())==r['external']
        assert sum(n for e,n in want.items() if e[1]=='parameter')==r['parameters']
        minus,plus=change(r['missing']),change(r['extra'])
        assert minus<=want and not minus&plus
        got=want-minus+plus
        assert signature(want)==r['expectedHash'] and signature(got)==r['resultHash']
        assert (sum(want.values()),sum(got.values()),sum((want&got).values()))==(r['want'],r['got'],r['common'])
        counts.update({f:r[f] for f in ('functions','want','got','common','external','parameters')})
    assert counts['got']==counts['want']==counts['common']+expected_diff
    return counts


def check_suffix(load,records,result):
    pure=result['rounds']['cproof']
    assert result['snapshots']['cproof']=='checkedvector.patch' and result['snapshots']['postfix']=='postfix.patch'
    assert set(pure)==set('haru xlsx webp opus zstd libzip brotli zng'.split())
    for p,i in pure.items():
        assert pairs(load,records,'cproof',p)==(0,0)
        assert i['roots']==i['native'] and not i['syntax'] and not i['partial']
    assert pairs(load,records,'postfix','capnp')==(26,0)
    assert pairs(load,records,'postfix','zstd')==(0,0)
    assert local_counts(load,records,'cproof','zstd',1)['common']==47100
    chosen={**dict.fromkeys(pure,'cproof'),'zstd':'postfix','poco':'qualitydev',
            'libzmq':'qualityextra','geos':'ordered','zxing':'checkedvector'}
    totals=Counter()
    for p,r in chosen.items():totals.update(local_counts(load,records,r,p))
    assert totals==dict(inputs=628,functions=7035,want=230609,got=230609,common=230609,external=4,parameters=82440)
    changes=load('review/postfix-locations.json')
    assert {item['project'] for item in changes}=={'zstd','capnp'}
    for item in changes:
        entries=list(check_deltas(records,item))
        for r in entries:
            x,y=r['proof']
            assert x['hash']==y['hash'] and x['roles']==y['roles']
        current,=[c for c in entries if c['positions']]
        assert len(current['positions'])==3
        assert {(x['from'],x['to']) for x in current['positions']}==({(1380,1381)} if item['project']=='zstd' else {(1126,1128)})
    checked=load('call-checked/postfix-capnp.json')
    assert len(checked)==33 and all(r['functions']==r['found'] and not r['diff'] for r in checked.values())
    assert sum(r['functions'] for r in checked.values())==1048
    assert validate_lambdas(load,'postfix','capnp')==17
    print('Local references (mixed rounds)',dict(totals),'and two verified source corrections')


def validate_lambdas(load,run,p):
    strict=load(f'selected/{run}-{p}.json')
    ref=load(f'selected/reference-{p}.json')
    proof=load(f'review/{run}-lambdas-{p}.json')
    different=0
    for k,row in strict.items():
        if not row['errors']:
            assert k not in proof
            continue
        data=proof[k]
        assert (data['raw'],data['reference'])==(row['raw'],ref[k]['digest'])
        want=Counter((caller,shape[1],shape[2],a,b) for caller,errors in row['errors'].items()
                     for cat,shape,a,b in errors if cat=='symbol')
        assert sum(want.values())==row['counts']['symbolDifferent']
        observed=Counter()
        for x in data['entries']:
            a,b=x['raw']
            assert a!=b and re.sub(r'\$_\d+','$_',a)==re.sub(r'\$_\d+','$_',b)
            assert x['sameId'] or x['sameSymbol']
            assert x['closure'][:2]==[row['file'],x['call']]
            site,=[z for z in ref[k]['functions'][x['caller']][2] if z[1:4]==[x['call'],x['callee'],a]]
            assert site[6].endswith('/'+x['declaration'][0]) and site[7]==x['declaration'][1]
            observed[x['caller'],x['call'],x['callee'],a,b]+=1
            different+=1
        assert observed==want
    return different

def check_inheritance(load,records,result):
    p='glslang'
    stages=('mapbase','mapkeys','override','hidden')
    series=[result['rounds'][s][p] for s in stages]
    assert len({d['clang_inputs_sha256'] for d in series})==1
    assert [d['total'] for d in series]==[16896,16706,16496,15504]
    assert all((d['entries'],d['syntax'],d['partial'],d['native'],d['strict_exit'])==(48,0,44,48,3) for d in series)
    for name,expected in [('assignment_location_semantics',[419,229,229,229]),
                          ('cpp_baseclass_semantics',[1811,1811,1706,1296]),
                          ('base_or_delegating_constructor',[1376,1376,1271,689]),
                          ('cpp_virtual_dispatch',[9434]*4)]:
        assert [d['diagnostics'][name] for d in series]==expected
    reference=load('selected/reference-glslang.json')
    for s in stages:
        assert pairs(load,records,s,p)==(0,0)
        if s=='mapbase':continue
        rows=load(f'selected/{s}-{p}.json')
        assert set(rows)==set(reference)==set(records[s,p][0])
        counts=Counter()
        for key,row in rows.items():
            assert not row['errors'] and row['reference']==reference[key]['digest']
            assert records[s,p][0][key]['sourceFile'].endswith('/'+row['file'])
            counts.update(row['counts'])
        assert counts['found']==counts['definitions']==1505
        assert counts['calls']==counts['extracted']==counts['aligned']==33776
        assert counts['symbolChecked']==23361 and counts['operandChecked']==22845
    proof=load('review/mapkeys-map.json')
    assert (proof['before'],proof['after'],proof['units'])==('mapbase','mapkeys',48)
    events=Counter()
    for key,row in proof['entries'].items():
        for side in ('before','after'):
            assert row[side]==records[proof[side],p][1][key]['sha256']
        assert records['mapkeys',p][0][key]['sourceFile'].endswith('/'+row['file'])
        assert len({e['line'] for e in row['events']})==len(row['events'])
        assert all(e['name'] and e['key'] for e in row['events'])
        events.update(str(e['right']) for e in row['events'])
    assert events==proof['counts']=={'4':188,'5':1,'2':1}
    assert sorted(len(e['events']) for e in proof['entries'].values())==[1,189]
    bases=load('review/hidden-bases.json')
    assert set(bases['versions'])==set(stages[1:])
    for s,entries in bases['versions'].items():
        assert len(entries)==35 and set(entries)==set(bases['versions']['hidden'])
        for key,entry in entries.items():
            assert entry['digest']==records[s,p][1][key]['sha256']
            assert entry['methods']==bases['versions']['mapkeys'][key]['methods']
            assert len(entry['methods'])==4
            if s!='hidden':
                assert not entry['edges'] and not entry['ctors']
                assert entry['gaps']==['hidden_member','unresolved_base','unresolved_base']
            else:
                assert not entry['gaps']
                assert entry['edges']==[list(t) for t in zip(bases['classes'][1:],bases['classes'])]
                assert [(a,b) for a,b,_ in entry['ctors']]==[(1045,993),(1046,993),(1491,1046),(1492,1045),(1507,1491)]
    print('glslang: 190 writes, 3 base edges and 5 constructor selections across 35 inclusions')


def field_counts(load, records, stage, p):
    import hashlib,json,posixpath
    def hash_counts(c):
        return hashlib.sha256(json.dumps(sorted(c.items()),separators=(',',':')).encode()).hexdigest()
    def narrow(counts,width):
        result=Counter()
        for e,n in counts.items():result[e[:width]]+=n
        return result
    refs=load(f'fields/reference-{p}.json')
    checked=load(f'fields/{stage}-{p}.json')
    packed=load(f'{stage}/{p}/packed.json')
    rows,_=records[stage,p]
    assert set(checked)==set(refs)=={k for k,r in rows.items() if r['language']=='c'}
    counts=Counter(units=len(refs))
    for k,r in checked.items():
        ref=refs[k]
        assert r['compiler']==ref['digest'] and r['source']==ref['source'] and r['raw']==packed[k]['sha256']
        assert rows[k]['sourceFile'].endswith('/'+r['file']) and r['functions']==len(ref['records'])
        want=Counter()
        outside=0
        for fn,events in ref['records'].items():
            for op,line,data in events:
                if op=='external':
                    outside+=1
                    continue
                name,path,decl,start=data.split('|')
                path=posixpath.normpath(path).removeprefix('/tmp/yasa-run/') if path else ''
                want[fn,op,name,line,path,int(decl),int(start)]+=1
        assert outside==r['external']
        assert sum(n for x,n in want.items() if x[2]=='')==r['anonymous']
        minus,plus=[Counter({tuple(e):n for e,n in r[cat]}) for cat in ('missing','extra')]
        assert minus<=want and not (minus&plus)
        found=(want-minus)+plus
        assert hash_counts(want)==r['expectedHash'] and hash_counts(found)==r['resultHash']
        assert r['got']==sum(found.values()) and r['want']==sum(want.values())
        for i in range(3,8):
            assert r['match'][i-3]==sum((narrow(want,i)&narrow(found,i)).values())
        counts.update({f:r[f] for f in ('functions','want','got','anonymous','external')})
        counts.update(form=r['match'][0],position=r['match'][1],decl=r['match'][-1])
        for e,n in minus.items():
            counts['system' if e[4].startswith('/usr/include/') else 'local']+=n
        counts['name_error']+=sum(n for e,n in r['differentNames'] if e[4] and e[2]!=e[-1])
    return counts


def check_fields(load,records,result):
    for stage in ('cproof','anonymous'):
        counts=Counter()
        for p,entry in result['rounds'][stage].items():
            assert entry['syntax']==entry['partial']==entry['total']==entry['strict_exit']==0
            assert pairs(load,records,stage,p)==(0,0)
            n=field_counts(load,records,stage,p)
            assert n['local']==({'xlsx':69,'brotli':2}.get(p,0) if stage=='cproof' else 0)
            counts.update(n)
        assert counts['functions']==6730 and counts['units']==588 and counts['anonymous']==2
        assert counts['want']==counts['got']==60038 and counts['system']==116
        assert counts['form']==counts['position']==(60036 if stage=='cproof' else 60038)
        assert counts['decl']==(59851 if stage=='cproof' else 59922)
        assert counts['name_error']==counts['external']==0
        print(stage,'C members',counts['form'],counts['decl'],'system declarations outside UAST',counts['system'])
    assert field_counts(load,records,'nested','xlsx')['local']==0
    for p in ('xlsx','glslang','capnp'):
        assert pairs(load,records,'nested',p)==((26,2) if p=='capnp' else (0,0))


def check_final_fields(load,records,result):
    """Rebuild record keys from the reference and the stored counter deltas."""
    import hashlib,json
    def digest(c):
        return hashlib.sha256(json.dumps(sorted(c.items()),separators=(',',':')).encode()).hexdigest()
    def delta(v):
        return Counter({tuple(row):n for row,n in v})
    projects=set(result['rounds']['matched'])
    assert projects==set('webp xlsx zstd zng libzip brotli haru opus'.split())
    for stage,total in [('cproof',64),('anonymous',88),('external',92),('matched',120)]:
        counts=Counter()
        for project in projects:
            rows,hashes=records[stage,project]
            prefix=f'{stage}/{project}'
            packed=load(prefix+'/packed.json')
            refs=load('layouts/reference-'+project+'.json')
            audit=load('layouts/'+stage+'-'+project+'.json')
            assert set(audit)==set(refs)==set(rows)
            for key,r in audit.items():
                ref=refs[key]
                assert r['raw']==packed[key]['sha256']
                assert (r['compiler'],r['source'])==(ref['digest'],ref['source'])
                want=Counter()
                for fn,events in ref['records'].items():
                    for tag,line,payload in events:
                        assert tag=='init'
                        _,labels,size=payload.split('|')
                        want[fn,line,int(size),labels]+=1
                missing,extra=delta(r['missing']),delta(r['extra'])
                assert missing<=want and not (missing&extra)
                actual=(want-missing)+extra
                assert digest(want)==r['expectedHash'] and digest(actual)==r['resultHash']
                assert r['want']==sum(want.values()) and r['got']==sum(actual.values())
                assert r['slots']==sum(k[2]*n for k,n in want.items())
                assert r['match'][-1]==sum((want & actual).values())
                if stage=='matched' and extra:
                    assert extra==Counter({('silk_NSQ_del_dec_avx2',409,1,'#0'):1}) and project=='opus'
                counts.update(want=r['want'],got=r['got'],slots=r['slots'],found=r['match'][-1])
            if stage not in ('external','matched'): continue
            entry=result['rounds'][stage][project]
            assert entry['syntax']==entry['partial']==entry['total']==entry['strict_exit']==0
            counts.update(field_counts(load,records,stage,project))
            for r in load('fields/'+stage+'-'+project+'.json').values():
                sites=delta(r['missing'])-delta(r['withoutSite'])
                assert not r['wrongSite'] and all(k[4].startswith('/usr/include/') for k in sites)
                assert digest(sites)==r['siteHash']
                assert sum(sites.values())==r['headerSites']==r['headerVerified']
                counts.update(verified=r['headerVerified'])
            count={'webp':12,'libzip':2}.get(project,0) if stage=='external' else 0
            assert pairs(load,records,stage,project)==(count,count)
            if stage=='matched':
                earlier=load('review/external-single-'+project+'.json')['results']
                changed={r['entry'] for r in earlier if r['bulk']!=hashes[r['entry']]['sha256']}
                assert changed=={r['entry'] for r in earlier if r['single']!=r['bulk']}
                assert all(r['single']==hashes[r['entry']]['sha256'] for r in earlier)
                assert all(rows[k]['timings'].get('expandedPchUnits') for k in changed)
                counts.update(changed=len(changed),hits=sum(r['timings'].get('expandedPchUnits',0) for r in rows.values()))
        assert counts['found']==total and counts['slots']==427
        if stage in ('external','matched'):
            assert counts['form']==counts['position']==60038 and counts['decl']==59922
            assert counts['verified']==(105 if stage=='external' else 116)
            counts.subtract(want=60038,got=60038)
        assert (counts['want'],counts['got'])==(120,121)
        print(stage,'record initializers',total,'of 120, extra vector initializer 1')
    assert counts['hits']==372 and counts['changed']==14
    assert pairs(load,records,'packid','capnp')==(26,0)
    assert pairs(load,records,'packid','glslang')==(0,0)
    pack=load('review/packid-packs.json')
    owners=load('review/packid-owners.json')['methods']
    assert len(pack['results'])==5 and sum(len(x['instances'])for x in pack['results'])==27
    assert Counter(x['proof'] for x in owners)=={'verbatim':85,'confirmed-default':9}
    assert sorted((r['entry'],label,symbol) for r in pack['results'] for label,_,methods in r['instances']
                  for symbol in methods)==sorted((m['entry'],m['owner'],m['symbol']) for m in owners)
    for r in pack['results']:
        for stage,key in [('nested','before'),('packid','after')]:
            assert r[key]==records[stage,'capnp'][1][r['entry']]['sha256']
    print('matched',counts['units'],'C units,',counts['hits'],'PCH hits, 14 differences resolved, 94 C++ template members checked')
