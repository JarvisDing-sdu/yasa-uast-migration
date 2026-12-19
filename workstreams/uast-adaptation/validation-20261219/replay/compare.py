"""Regression witnesses discovered on the three development projects.

All locations are assertions in the evaluator. None of these enter the converter.
Compare multisets, including repeated headers. Keep a distinction between
retaining operands and actually resolving a write.
"""
from collections import Counter
import json
from pathlib import Path
import sys

from look import D, trees, walk, pos, desc
from witnesses import kind, name

if not __debug__:
    raise RuntimeError("Assertions must be enabled")


def compare(p):
    a,b = [json.loads((D/r/(p+'.audit.json')).read_text()) for r in ['before','after']]
    assert a['definitions'] == b['definitions']
    extra = Counter(b['calls']) - Counter(a['calls'])
    lost = Counter(a['calls']) - Counter(b['calls'])
    renamed = 0
    for site, n in lost.items():
        # Match the corrected placeholder at the identical unit, path and line.
        assert p == 'zxing' and site.endswith(('/Matrix.h|78|_', '/Matrix.h|86|_'))
        corrected = site[:-1] + 'operator()'
        assert extra[corrected] == n
        extra[corrected] -= n
        renamed += n
    delta = Counter(k.split('|')[-1] for k in extra.elements())
    events, old, new = Counter(), Counter(), Counter()
    for row, t in trees('before', p):
        for n in walk(t):
            k = n.get('_meta', {}).get('clang', {}).get('kind')
            if n['type']=='Noop' and k in ('CompoundAssignOperator','BinaryOperator','CXXDefaultInitExpr'):
                f,l = pos(n)
                old[row['entryId'],str(Path(f).relative_to(D/p)),l] += 1
            if p=='recast' and n['type']=='AssignmentExpression' and n['left']['type']=='CallExpression':
                assert not n['left']['_meta'].get('clangIndexedReference')
                f,l = pos(n)
                old[row['entryId'],str(Path(f).relative_to(D/p)),l,desc(n)] += 1
    assert not b['source_sites'].get('missing operand or default')
    for row, t in trees('after',p):
        for n in walk(t):
            if n['type'] not in ('AssignmentExpression','Literal','TupleExpression','Sequence','ConditionalExpression'):
                continue
            m = n.get('_meta',{})
            f,l = pos(n)
            if not f or not Path(f).is_relative_to(D/p):
                continue
            key = row['entryId'],str(Path(f).relative_to(D/p)),l
            path = Path(f).name
            if p=='recast' and n['type']=='AssignmentExpression' and n['left']['type']=='CallExpression':
                left = n['left']
                assert left['_meta']['clangIndexedOwner']=='m_impl' and left['_meta']['clangIndexedReference']=='m_data'
                assert name(left['callee'])=='operator[]' and len(left['arguments'])==1
                new[key+(desc(n),)] += 1
                events['nested write'] += 1
            if key not in old:
                continue
            if m.get('clangAggregateFieldDefault',{}).get('kind')=='DeclRefExpr':
                assert n['type']=='Literal' and n['value']==0
                origin=m['clangAggregateFieldDefault']['definition']
                assert origin['sourcefile'].endswith('/Content.h') and origin['start']['line']==27
                events['enum'] += 1
            elif m.get('clangDeferredAssignment'):
                left,right = n['elements']
                assert right['type']!='Noop'
                if path=='BitArray.h':
                    assert left['operator']=='<<=' and m['clangDeferredAssignment']['operator']=='|='
                else:
                    assert name(left['callee'])==('operator()' if path=='Matrix.h' else 'back')
                events['deferred'] += 1
            elif p=='zxing' and n['type']=='Sequence' and path=='BitArray.h':
                stores = kind(n,'AssignmentExpression')
                assert [s['operator'] for s in stores]==['<<=','|=']
                assert all(s['left']['name']=='val' for s in stores)
                events['chained'] += 1
            elif p=='geographic' and n['type']=='ConditionalExpression':
                targets = [name(s['left']) for s in kind(n,'AssignmentExpression')]
                if len(targets)==2 and path=='GeoidEval.cpp':
                    continue
                assert targets=={'GeoCoords.cpp':['_northing','_easting'],'ConicProj.cpp':['lat2','lat1'],
                                 'GeoidEval.cpp':['height','easting','northing']}[path],targets
                events['conditional'] += 1
            else:
                continue
            new[key] += 1
    assert old==new, (p,len(old),len(new),list((old-new).items())[:1],list((new-old).items())[:1])
    positions = Counter(f'{x[1]}:{x[2]}' for x in old.elements())
    return dict(checked=dict(events), files_and_lines=len(positions), locations=positions,
                affected_units=len({x[0] for x in old}), extra_calls=dict(delta),
                renamed=renamed, missing_calls=sum(lost.values())-renamed,
                definitions_unchanged=True)


if __name__=='__main__':
    result = {p: compare(p) for p in ('recast','zxing','geographic')}
    (D/'comparison.json').write_text(json.dumps(result,indent=2)+'\n')
    for p,r in result.items():
        print(p,r['checked'],r['extra_calls'])
