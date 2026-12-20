"""Independent checks on archived compiler output and run logs. No Engine invocation."""
from collections import Counter
from pathlib import Path
import json,re
import compare, numeric
from reference import digest, sha, standard, here, support
from compare import identifiers, trace, score, config
from cases import development
from interactions import interactions
from transfer import transfer
from holdout import holdout
from integer_cases import programs
from units import builds

groups=('dev','move','combo','units','blind','numbers','unseen')
numeric_groups=('numbers','unseen')
baseline=('base','move0','comb0','units0','blind0','ints0','fresh0')
auto=tuple('check9-auto-'+k for k in groups[:5])+('ints9auto','fresh9auto')
cli=tuple('check9-off-'+k for k in groups[:5])+('ints9off','fresh9off')
history={
  'stage1':('dev',1),'move1':('move',1),'move2':('move',2),'comb2':('combo',2),'comb3':('combo',3),
  'units4':('units',4),'units5':('units',5),
  'check5-off-dev':('dev',5),'check5-off-move':('move',5),
  'check6-auto-blind':('blind',6),'check6-off-blind':('blind',6),'ints7':('numbers',7)
}
rounds={**dict(zip(baseline,zip(groups,[0]*len(groups)))),**history,
        **dict(zip(auto,zip(groups,[9]*len(groups)))),**dict(zip(cli,zip(groups,[9]*len(groups))))}

def unique(pairs):
    d={}
    for k,v in pairs:
        if k in d: raise ValueError('duplicate key '+str(k)[:100])
        d[k]=v
    return d

def read(path):
    if not path.exists() and path.name=='uast.json':
        from compression import zstd
        return zstd.decompress(path.with_suffix('.json.zst').read_bytes())
    return path.read_bytes()

def obj(path):
    return json.loads(read(path),object_pairs_hook=unique)

def sig(x):
    return sha(json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode())

def suite_sources(group,root,name,case):
    if group=='units':
        folder=root/name.rsplit('_',1)[0]/'src'
        return {f:folder/f for f in case['files']}
    filename='main.'+case['lang']
    return {filename:(root/name/filename if group in numeric_groups else root/name/'src'/filename)}

def ground(root,group):
    """Regenerate text in memory and compare all three native traces to each written expectation."""
    folder=root/group
    ticket=obj(folder/'reference.json')
    plan=obj(folder/'plan.json')
    assert ticket['plan']==digest(folder/'plan.json')
    cases=plan['cases']
    assert cases
    source=folder/('output.c' if group in numeric_groups else 'support.c')
    assert digest(source)==plan['support'] and source.read_text()==(numeric.helper if group in numeric_groups else support)
    groupname=dict(dev='development',move='transfer',combo='interactions',numbers='readback',blind='holdout').get(group,group)
    assert plan['group']==groupname
    if group in numeric_groups:
        originals={n:(l,s,[[i,v] for i,v in e]) for n,l,s,e in programs(groupname)}
    elif group=='units':
        originals={n+'_'+str(o):(files,want[o]) for n,files,want in builds() for o in (0,1)}
    else:
        originals=dict(dict(dev=development,combo=interactions,move=transfer,blind=holdout)[group]())
    assert list(originals)==list(cases)
    assert set(ticket.get('proofs',ticket.get('trials',{})))==set(cases)
    for name,item in cases.items():
        paths=suite_sources(group,folder,name,item)
        if group=='units':
            files,want=originals[name]
            assert item['expected']==want and name.endswith('_'+str(item['offset']))
            assert {n:p.read_text() for n,p in paths.items()}==files
            assert len(files)==4 and item['main'].startswith('main.')
            assert {n:digest(p) for n,p in paths.items()}==item['files']
            assert item['sites']==[i for i,line in enumerate(files[item['main']].splitlines(),1) if 'observe_value(' in line]
            actual=ticket['trials'][name]
            assert [(a['cc'],a['cxx'],a['opt']) for a in actual]==[
                ('clang','clang++','-O0'),('clang','clang++','-O2'),('gcc','g++','-O2')]
        else:
            p,=paths.values()
            assert digest(p)==item['sha']
            if group in numeric_groups:
                lang,text,expected=originals[name]
                assert lang==item['lang'] and p.read_text()==text and item['expected']==expected
                assert [n for n,v in expected]==[n for n,line in enumerate(text.splitlines(),1) if line.strip().startswith('observe_integer(')]
                actual=ticket['trials'][name]
            else:
                text,sites=originals[name]
                assert name.endswith('-'+item['lang']) and p.read_text()==text and item['sites']==list(sites)
                assert item['expected']==''.join(sites.values()) and set(item['expected'])==set('AB_')
                proof=folder/name/'reference.json'
                assert digest(proof)==ticket['proofs'][name] and obj(proof)['source']==item['sha']
                actual=obj(proof)['trials']
            clang,gcc=('clang','gcc') if item['lang']=='c' else ('clang++','g++')
            assert [x['compiler'] for x in actual]==[clang,clang,gcc]
            assert [x['flags'][1] for x in actual]==['-O0','-O2','-O2']
            for trial in actual:
                assert trial['flags'][0]==standard(item['lang'])
                assert sorted(trial['flags'][2:])==sorted(['-Wall','-Wextra','-Werror','-pedantic-errors'])
        lines=item['expected'] if group in numeric_groups else zip(item['sites'],item['expected'],strict=True)
        required=''.join(f'{n} {value}\n' for n,value in lines)
        assert [x['output'] for x in actual]==[required]*3
    return plan

def graph_check(report,name,filename,sites,integer):
    """A missing observation call cannot pass as a correct negative."""
    domain,=report['domains']
    assert domain['domainId']==domain['profileId']==name
    graph=domain['graph']
    method='observe_integer' if integer else 'observe_value'
    seen=[]
    for key,edge in graph['edges'].items():
        target=edge['targetNodeId']
        if not target.endswith('.'+method):continue
        assert key==edge['id'] and graph['nodes'][target]['id']==target
        source=graph['nodes'][edge['sourceNodeId']]['funcDef']
        assert source['name']=='main' and source['loc']['sourcefile']==filename
        loc=edge['callSite']['loc']
        assert loc['sourcefile']==filename and type(loc['start']['line']) is int
        assert loc['start']['line']==loc['end']['line']
        seen.append(loc['start']['line'])
    assert sorted(seen)==sites,(name,seen,sites)

def tree_check(ast,source,gaps=None):
    assert ast['type']=='CompileUnit' and ast['language']==Path(source).suffix[1:]
    assert ast['_meta']['parseErrors']==[] and ast['_meta']['clangBackend']['unsupported']==(gaps or {})

def case_check(root,run,group,name,item,mode):
    integer=group in numeric_groups
    base=root/run/name
    source_files=suite_sources(group,root/group,name,item)
    db=base/'compile_commands.json'
    profile=base/'profile.json'
    driver,requested=('native','auto') if mode=='auto' else ('cli','off')
    entries=obj(db)
    main=item['main'] if group=='units' else 'main.'+item['lang']
    assert len(entries)==(3 if group=='units' else 1)
    assert {Path(e['file']).name for e in entries}==set(source_files)-{'api.h'}
    srcdir=Path(entries[0]['directory'])
    actualsrc=next(iter(source_files.values())).parent.relative_to(root)
    assert srcdir.is_absolute() and srcdir.parts[-len(actualsrc.parts):]==actualsrc.parts
    sources={str(srcdir/k):p.read_text().splitlines() for k,p in source_files.items()}
    filename=str(srcdir/main)
    sites=[n for n,_ in item['expected']] if integer else item['sites']
    units={}
    profile_units=[]
    for e in entries:
        file=e['file']
        basename=Path(file).name
        assert file in sources and e['directory']==str(srcdir)
        lang=Path(file).suffix[1:]
        flags=['-DOFFSET='+str(item['offset'])] if group=='units' else []
        assert e['arguments']==[('clang' if lang=='c' else 'clang++'),standard(lang),*flags,'-c',file]
        entry=identifiers(e)
        profile_units.append(dict(entryId=entry,domainId=name))
        uid=sha(json.dumps([name,name,entry],separators=(',',':')).encode())
        assert uid not in units
        units[uid]=file
        if not integer:
            ast=obj(base/(basename+'.tree.json' if group=='units' else 'tree.json'))
            tree_check(ast,file)
            md=ast['_meta']['compilerDump']
            assert md['entryId']==entry and md['sourceFile']==file and md['directory']==str(srcdir)
            assert md['argv']==e['arguments'] and md['status']=='no_syntax_errors'
            assert md['frontend']['actual']==driver and md['frontend']['requested']==requested
            assert Path(md['compilationDatabase']).parts[-3:]==(run,name,db.name)
    assert obj(profile)==dict(version=1,profileId=name,units=profile_units)
    seen=[]
    for label in (['report'] if integer else ['a','b']):
        report=base/label
        rule=base/('rules.json' if integer else label+'.json')
        expected_rules=([dict(checkerIds=['taint_flow_c_cpp_input'],sources={},sinks={})] if integer else config(label))
        assert obj(rule)==expected_rules
        status=obj(report/'analysis-manifest.json')
        assert status['nativeExtractor']==mode and status['profileId']==name
        # The historical integer baseline contains one incomplete conversion.
        # Preserve that run and require agreement with its tree and compiler log.
        state=status['status']
        assert state=='complete' or (state=='partial' and integer and run in baseline)
        assert status['language']=='c-cpp' and status['astBackend']=='clang'
        assert status['inputs']==dict(compileCommands=digest(db),buildProfile=digest(profile),ruleConfig=digest(rule))
        assert not status['uncoveredSources'] and not status['unselected'] and not status['diagnostics']
        domain,=status['domains']
        assert domain['domainId']==name and domain['status']==state and domain['entryPointCount']==1
        assert sorted(domain['units'])==sorted(units) and len(status['units'])==len(units)
        assert {u['unitId']:u['sourceFile'] for u in status['units']}==units
        for u in status['units']:
            assert u['domainId']==name and u['status']==('analyzed' if state=='complete' else 'partial')
            assert u['frontend']['actual']==driver and u['frontend']['requested']==mode
            assert re.fullmatch('[0-9a-f]{64}',u['artifactHash'])
            ast=obj(report/'units'/u['unitId']/'uast.json')
            gaps=ast['_meta']['clangBackend']['unsupported']
            assert bool(gaps)==(state=='partial')
            assert u['diagnostics']==[dict(code='clang_conversion_partial',message=f'{k}: {v}') for k,v in gaps.items()]
            tree_check(ast,u['sourceFile'],gaps)
            assert ast['_meta']['cFamily']==dict(unitId=u['unitId'],profileId=name,domainId=name,sourceFile=u['sourceFile'])
        graph_check(obj(report/'callgraph.json'),name,filename,sites,integer)
        if not integer:
            seen.append(trace(obj(report/'report.sarif'),filename,sites,label,sources))
    row=dict(case=name,frontend=driver)
    if integer:
        events=[json.loads(line,object_pairs_hook=unique) for line in read(base/'measure.jsonl').splitlines()]
        for e in events:
            value=e['first']['value']
            assert value is None or type(value) is int and e['first']['kind']=='Literal'
        row.update(status=state,**numeric.assess(item,events,filename))
    else:
        row.update(gaps={},**score(item,seen))
        if group!='units':row.update(sha=item['sha'])
    assert row==obj(base/'result.json'),(run,name)
    return row

def summary(rows):
    counts=Counter()
    statuses=Counter()
    for row in rows:
        total=len(row['expected'])
        counts['builds']+=1
        counts['observations']+=total
        counts['wrong']+=len(row['wrong'])
        counts['correct']+=total-len(row['wrong'])
        counts['affectedBuilds']+=int(bool(row['wrong']))
        if 'ordered' in row:
            counts['partial']+=row['status']=='partial'
            counts['missingValue']+=row['unresolved']
            counts['outOfOrderBuilds']+=not row['ordered']
            counts['zeroes']+=sum(value==0 for _,value in row['expected'])
            assert len(row['actual'])==total and row['ordered']
        else:
            counts['duplicates']+=row['repeats']
            for expected,actual in zip(row['expected'],row['actual'],strict=True):
                statuses[expected+' -> '+actual]+=1
                counts['missedByBinaryComparison']+=(expected in 'AB' and actual!='_' and expected!=actual)
                counts['bothLabels']+=actual=='+'
                counts['otherLabel']+=expected in 'AB' and actual in 'AB' and actual!=expected
                counts['emptyExpected']+=expected=='_'
    result=dict(counts)
    if statuses:result['matrix']=dict(sorted(statuses.items()))
    return result

def run_check(root,run,group,plan):
    record=obj(root/run/'run.json')
    mode=record.get('requested','auto')
    assert mode==('off' if run.endswith('off') or '-off-' in run else 'auto')
    assert record['selection']==list(plan['cases'])
    assert record['suite']==digest(root/group/'plan.json')
    if group in numeric_groups:
        w=obj(root/run/'worker.json')
        assert w['before'].count(numeric.entry)==1 and w['after']==w['before'].replace(numeric.entry,numeric.entry+'\n'+numeric.hook)
        assert sha(w['before'].encode())==record['engine'][str(numeric.worker)]
        assert sha(w['after'].encode())==record['observedWorker']
        assert record['observer']==digest(here/'observe.cjs')
    rows=[case_check(root,run,group,n,c,mode) for n,c in plan['cases'].items()]
    assert rows==obj(root/run/'results.json')
    return rows

def all_rounds(root,versions=None,verbose=False):
    plans={g:ground(root,g) for g in groups}
    stats={}
    fingerprints={}
    matrix={}
    for r,(g,n) in rounds.items():
        engine=obj(root/r/'run.json')['engine']
        if versions: assert sig(engine)==versions[str(n)]['signature']
        fingerprints.setdefault(n,sig(engine))
        assert fingerprints[n]==sig(engine)
        rows=run_check(root,r,g,plans[g])
        stats[r]=dict(group=g,version=n,**summary(rows))
        if verbose: print(r,stats[r]['wrong'],stats[r]['observations'],flush=True)
        matrix[r]=rows
    assert len(set(fingerprints.values()))==len(fingerprints)
    for a,b in zip(auto,cli,strict=True):
        assert len(matrix[a])==len(matrix[b])
        for x,y in zip(matrix[a],matrix[b],strict=True):
            assert x['frontend']=='native' and y['frontend']=='cli'
            assert {**x,'frontend':'cli'}==y
            assert x['expected']==x['actual'] and not x['wrong'] and not x.get('repeats')
    for r in (baseline[4],auto[4],cli[4],'check6-auto-blind','check6-off-blind'):
        items={x['case']:x for x in matrix[r]}
        for n,x in items.items():
            if '-swapped-' not in n:continue
            control=items[n.replace('-swapped-', '-')]
            for key in ('actual','expected'):
                assert control[key].translate(str.maketrans('AB','BA'))==x[key]
    combined={}
    for title,lst in [('before',baseline),('native',auto),('cli',cli)]:
        def merge(chunk):return summary([x for r in chunk for x in matrix[r]])
        combined[title]={'markerRepair':merge(lst[:4]),'markerChallenge':merge(lst[4:5]),'marker':merge(lst[:5]),
                         'integerRepair':merge(lst[5:6]),'integerChallenge':merge(lst[6:]),'integer':merge(lst[5:])}
    return dict(rounds=stats,totals=combined,versions=fingerprints)

if __name__=='__main__':
    import sys
    result=all_rounds(Path(sys.argv[1]),verbose=True)
    print(json.dumps(result['totals']['before'],indent=2))
