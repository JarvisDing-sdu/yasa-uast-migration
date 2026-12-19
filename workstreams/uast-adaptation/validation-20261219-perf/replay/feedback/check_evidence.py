"""Offline checks for the feedback rounds. Always keep raw and reviewed differences."""
from collections import Counter
import re

def delta(data):
    rows=[f for r in data.values() for f in r['diff']]
    return len(rows),sum(len(f['missing']) for f in rows),sum(len(f['added']) for f in rows)


def reviewed(load,records,selected,receivers=False):
    """Recompute every event denominator and check each translation unit and digest."""
    totals={}
    for lang,prefix,origin,collection in [('c','event-operations','events','records'),
                                          ('cpp','method-bindings','method-bindings','functions')]:
        counts=Counter()
        excluded=Counter()
        n=functions=no_functions=0
        if receivers and lang=='cpp':
            prefix,origin='call-receivers','method-calls'
        for project,run in selected.items():
            rows,_=records[run,project]
            keys={k for k,row in rows.items() if row['language']==lang}
            if not keys:continue
            compiled=load(f'{origin}/reference-{project}.json')
            audited=load(f'{prefix}/{run}-{project}.json')
            assert set(compiled)==set(audited)==keys
            for key in keys:
                ref=compiled[key]
                row=audited[key]
                fns=ref[collection]
                assert row['functions']==len(fns)==row['exported' if lang=='c' else 'found']
                assert rows[key]['sourceFile'].endswith('/'+row['primary' if lang=='c' else 'file'])
                assert all(re.fullmatch('[0-9a-f]{64}',v) for v in [row['raw'],ref['digest'],ref['source']])
                if lang=='cpp':
                    assert row['partial']==bool(rows[key]['conversionDiagnostics'])
                    if receivers:assert not row['placeholderArguments']
                expected=Counter(event[0] for fn in fns.values() for event in (fn if lang=='c' else fn[2]))
                assert expected==row['reference']==row['common']==row['actual'] and not row['diff']
                counts.update(expected)
                excluded.update(row.get('excluded',{}))
                n+=1
                functions+=len(fns)
                no_functions+=not fns
        totals[lang]=(n,functions,sum(counts.values()),no_functions)
        if lang=='c':
            assert counts['assign']==49851 and counts['CallExpr']==33726
            assert sum(excluded.values())==2476
            assert sum(v for k,v in excluded.items() if k.startswith('unevaluated '))==4
        else:
            assert counts['CXXMemberCallExpr']==68558
    assert totals['c']==(579,6782,150644,32)
    assert totals['cpp'][:3]==(1101,13085,222139)
    return totals


def verify_feedback(load,records,result,verify_single):
    runs=result['rounds']
    assert result['snapshots']['independent']==result['snapshots']['stable']=='keyed.patch'
    assert result['snapshots']['fresh']==result['snapshots']['latest']=='latest.patch'
    differences={}
    for run in ('latest','fresh','bound','switch','strong','keyed','stable','independent','extent','suspended','closure'):
        differences[run]=sum(verify_single(load,run,p,*records[run,p]) for p in runs[run])
    assert (differences['latest'],differences['fresh'],differences['stable'],differences['independent'])==(35,17,46,0)
    selected={p:s for s in ('stable','independent') for p in runs[s]}
    assert len(selected)==22
    projects=[runs[r][p] for p,r in selected.items()]
    assert [sum(r[k] for r in projects) for k in ['entries','files','partial','total']]==[1680,1669,1013,198927]
    assert sum(len(r['assertions']) for r in projects)==45
    assert all(not row['conversionDiagnostics'] for p,s in selected.items() for row in records[s,p][0].values() if row['language']=='c')
    assert sum(v for row in projects for k,v in row['diagnostics'].items() if k in
               ('dependent_member_resolution','dependent_name_resolution','dependent_construction'))==136578
    assert delta(load('event-operations/stable-opus.json'))==(3,5,0)
    assert delta(load('event-operations/extent-opus.json'))==(0,0,0)
    old=load('methods/stable-zxing.json')
    assert sum(row['functions']-row['found'] for row in old.values())==2
    assert all(row['found']==row['functions'] for row in load('methods/suspended-zxing.json').values())
    assert delta(load('method-details/closure-zxing.json'))==(11,0,30)
    def events(prefix):
        return Counter((entry,k,*event) for entry,row in load(prefix+'/reference-zxing.json').items()
                       for k,fn in row['functions'].items() for event in fn[2])
    first,second=events('method-details'),events('method-bindings')
    assert not first-second and Counter(e[-1] for e in (second-first).elements())=={'get':30}
    assert not load('next/switch-bound.json')['match']
    for name in ['switch','suspended']:
        switch=load('next/switch-'+name+'.json')
        assert switch['match'] and len(switch['actual']['calls'])==108
        assert switch['actual']['branches']==dict(CaseStmt=41,DefaultStmt=1,SwitchStmt=3)
    a=load('next/array-bound-checked.json')
    assert a['before']['call_list']==a['single']['call_list']==a['batch']['call_list']
    assert a['batch']['calls']==1390 and a['batch']['writes']==57
    assert load('review/strong-projection.json')['writes']==55
    assert sum(r['count'] for r in load('review/keyed-signed-key.json'))==4
    missing=load('evidence/independent-directory/libzip.out')
    assert missing['expected']==117 and missing['selected']==116 and missing['issues']
    quota=load('evidence/independent-quota/brotli/manifest.json')
    assert len(quota['results'])==30 and quota['total']==32
    assert Counter(r['status'] for r in quota['results'])==dict(no_syntax_errors=20,failed=10)
    print('22 project baseline, compared units',sum(r['entries'] for r in projects),'raw differences',differences['stable'])
    selected.update(opus='extent',abseil='suspended',zxing='closure')
    print('Structural comparisons after focused fixes (different snapshots)',reviewed(load,records,selected))
    from .verify_changes import check_quality,check_suffix,check_inheritance,check_fields,check_final_fields
    check_quality(load,records,result,verify_single,reviewed)
    check_suffix(load,records,result)
    check_inheritance(load,records,result)
    check_fields(load,records,result)
    check_final_fields(load,records,result)
