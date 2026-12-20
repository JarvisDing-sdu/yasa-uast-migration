"""Compare R11 and R12 without changing the first GLib measurements or their labels."""
import json
from pathlib import Path
import re
import zlib
from readback import catalog, digest, flags, here, identifiers, obj, programs, sha, sig
from receipts import latest, recheck, summary, validated, verify_inputs, worker
from check_values import plans, read_one
from glib_transfer import name_hash
from bundle import open_archive

panel_hashes={**plans,'glib':name_hash,
              'aliases':'c8fc3282e9d10b1e97fce7fedf56a3c377abe2587f4cb219dd91f232706d8690'}
example_names=('g-last-c','g-last-cpp')


def nodes(node):
    if isinstance(node,list):
        for v in node:yield from nodes(v)
    elif isinstance(node,dict):
        yield node
        for key,v in node.items():
            if key not in ('loc','_meta'):yield from nodes(v)


def edge(bank,run,mode,name):
    folder=bank/run/mode/name/'observed/report'
    unit,=obj(folder/'analysis-manifest.json')['units']
    path=folder/'units'/unit['unitId']
    uast=obj(path/'uast.json')
    operator,=[v for v in nodes(uast) if v.get('type')=='BinaryExpression' and v.get('operator')=='-']
    assert operator['left']['property']['name']=='len' and operator['right']['value']==1
    assert operator['_meta']['originalLocation']['start']['line']==8
    return path,operator['_meta']['clang']


def collect_type(work):
    # AST ids are valid only within the same invocation and translation unit.
    output=[]
    for run in ('glib11','glib12'):
        for mode in catalog.modes:
            for name in example_names:
                path,meta=edge(work,run,mode,name)
                raw=path/('native/tree.json' if mode=='auto' else 'compiler-ast.json')
                data=raw.read_bytes() if raw.exists() else zlib.decompress(Path(str(raw)+'.zlib').read_bytes())
                node,=[n for n in nodes(json.loads(data)) if n.get('id')==meta['id'] and n.get('kind')=='BinaryOperator']
                output.append(dict(run=run,mode=mode,name=name,sha=sha(data),node={k:node[k] for k in
                                   ['id','kind','opcode','type']},uast=meta))
    return output


def type_receipt(transfer,final):
    observed=obj(final/'type-proof.json')
    assert len(observed)==8
    seen=set()
    for entry in observed:
        run,mode,name=entry['run'],entry['mode'],entry['name']
        seen.add((run,mode,name))
        assert run in ('glib11','glib12') and name in example_names and mode in catalog.modes
        _,meta=edge(transfer if run=='glib11' else final,run,mode,name)
        node=entry['node']
        assert meta==entry['uast'] and node['id']==meta['id']
        assert meta['kind']==node['kind']=='BinaryOperator' and node['opcode']=='-'
        assert node['type']['qualType']==meta['type']=='guint'
        assert node['type']['desugaredQualType']=='unsigned int'
        assert meta.get('integerType')==('unsigned int' if run=='glib12' else None)
        assert re.fullmatch('[0-9a-f]{64}',entry['sha'])
    assert len(seen)==8


def score(previous,transfer,final):
    type_receipt(transfer,final)
    raw=obj(final/'system-origin.json')
    earlier=obj(previous/'system-origin.json')['vis11']
    assert set(raw)==set(earlier)==set(catalog.modes)
    for mode in catalog.modes:
        # The full declaration index contains process-local declaration ids.
        # Compare the actual initializer rows, positions, input text and line map.
        assert re.fullmatch('[0-9a-f]{64}',raw[mode]['declarations'])
        assert raw[mode]=={**earlier[mode],'declarations':raw[mode]['declarations']}
    rows=[]
    cases={}
    observed_workers=set()
    for group,(module,before,after) in recheck.items():
        reference={'glib':transfer,'aliases':final}.get(group,previous)
        folder=final/group
        plan=verify_inputs(folder,module)
        assert digest(folder/'plan.json')==panel_hashes[group]
        for f in ['plan.json','reference.json','helper.c']:
            assert digest(folder/f)==digest(reference/group/f)
        for bank,tag,code in [(reference,before,validated),(final,after,latest)]:
            observed_workers.add(worker(bank/tag,code))
            assert obj(bank/tag/'run.json')==dict(plan=panel_hashes[group],paired=True,
                                        selection=list(plan['cases']),modes=catalog.modes)
        for name,source,item in programs(module):
            assert name not in cases
            first,g0,c0=read_one(reference,before,plan,name,item)
            last,g1,c1=read_one(final,after,plan,name,item)
            assert c0==c1 and g0==g1 and last==item['expected'],(group,name,first,last)
            if group not in ('aliases','glib'):assert first==last
            cases[name]=dict(code=source,diagnostics=g1,calls=c1,group=group,language=item['lang'])
            initial=[int(x) for x in re.search(r'data\[\d+\]=\{([0-9,]+)\}',source)[1].split(',')]
            indices=[int(k) for k in re.findall(r'observe_integer\(data\[(\d+)\]',source)]
            assert len(indices)==len(set(indices))==6
            for pos,(line,value),(s0,v0),(s1,v1) in zip(indices,item['expected'],first,last,strict=True):
                assert line==s0==s1 and type(v1) is int
                rows.append(dict(group=group,name=name,language=item['lang'],index=pos,line=line,initial=initial[pos],
                    expected=value,before=v0,after=v1,comparison='r11',before_diagnostics=sum(g0.values()),
                    after_diagnostics=sum(g1.values()),system_initializers=29 if group=='vision' else 0))
    assert len(observed_workers)==1 and len(cases)==120 and len(rows)==720
    scores={group:summary([r for r in rows if r['group']==group]) for group in recheck}
    scores['all']=summary(rows)
    scores['languages']={lang:summary([r for r in rows if r['language']==lang]) for lang in ('c','cpp')}
    scores['matched_pairs']=len(cases)*2
    assert scores['aliases']['before']==80 and scores['glib']['before']==118
    assert {r['name'] for r in rows if r['group']=='glib' and r['before']!=r['expected']}==set(example_names)
    assert scores['all']['before']==702 and scores['all']['after']==720
    return rows,cases,scores
