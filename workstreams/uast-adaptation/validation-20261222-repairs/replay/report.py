"""Audit the sealed run. Default mode compares all derived outputs without replacing them."""
import argparse
import csv
import io
import json
from pathlib import Path
import re

from benchmark import PRIOR, BEFORE, AFTER, obj, sig, digest, signature
from evidence import DEST, open_bank, open_archive, BUNDLE, HEADERS
import behavior_checks
import structural_checks
import regression_sets
import cache_pair


def version_checks(directory, bank, original, engine):
    ver = obj(directory/'versions.json')
    baseline = obj(original/'versions.json')
    assert ver['before']==sig(ver['old'])==baseline['engine']==BEFORE
    assert ver['after']==sig(ver['new'])==AFTER
    assert baseline['sources']==ver['old'] and set(ver['old'])==set(ver['new'])
    assert sorted(key for key,v in ver['new'].items() if ver['old'][key]!=v)==ver['changed']
    assert ver['prior']==digest(PRIOR.parents[1]/'validation-20261221-semantics/evidence/changes.patch')
    assert ver['measurement']==digest(BUNDLE) and ver['headers']==digest(HEADERS)
    assert ver['incremental']==digest(directory/'engine.patch')
    if engine:
        assert signature(engine)==ver['new']
        assert all(digest(engine/f)==h[1] for f,h in ver['tests'].items())
    counts = {}
    inputs = {}
    for key in ('types','semantics','cpp','frontend','mixed'):
        claim = obj(bank/'suites'/(key+'.json'))
        log = bank/'suites'/(key+'.log')
        assert claim['engine']==AFTER and claim['exit']==0 and claim['sha256']==digest(log)
        assert claim['helper']==ver['new']['native/clang-extractor/build/yasa-clang-extractor']
        if key=='types':
            assert claim['command']==['npm','run','typecheck'] and not claim['files']
        else:
            assert not (set(inputs)&set(claim['files']))
            inputs.update(claim['files'])
            assert {f for f in claim['command'] if f.endswith('.ts')}==set(claim['files'])
            parsed = {status:int(n) for n,status in re.findall(
                r'^\s+(\d+) (passing|pending|failing)\b',log.read_text(),re.M)}
            assert claim['counts']==parsed and parsed['passing']>0 and not parsed.get('failing',0)
            counts[key]=parsed
    assert all(inputs[k]==v[1] for k,v in ver['tests'].items())
    if engine:
        assert all(digest(engine/k)==h for k,h in inputs.items())
    return ver,dict(before=BEFORE,after=AFTER,engineBase=baseline['engine_base'],uast=baseline['uast'],
                    environment=obj(bank/'libxmp/build.json')['versions'],typecheck=True,tests=counts,
                    passing=sum(s['passing'] for s in counts.values()),pending=sum(s.get('pending',0) for s in counts.values()))


def intermediate(directory, bank):
    """Keep the failing control, separate from the results used for the tables."""
    path = directory/'iterations.tar.xz'
    if not path.exists():
        return None
    snapshots = open_archive(path)
    failure = obj(snapshots/'permissive/frontend.json')
    assert failure['exit']!=0 and failure['sha256']==digest(snapshots/'permissive/frontend.log')
    assert '3 !== 4' in (snapshots/'permissive/frontend.log').read_text()
    assert '1 failing' in (snapshots/'pre-field-test.log').read_text()
    assert '2 passing' in (snapshots/'guard-test.log').read_text()
    versions = []
    for label in ['before-origin','permissive','checked']:
        root = bank if label=='checked' else snapshots/label
        if label!='checked':
            v = obj(root/'versions.json')
            assert v['incremental']==digest(root/'engine.patch') and sig(v['new'])==v['after']
            assert v['before']==BEFORE and obj(root/'values.json')['engine']==v['after']
            if label=='permissive':
                assert v['after']==failure['engine']
        counts = {}
        for mode in ('auto','off'):
            n = 0
            for case in ('cpp-return1','cpp-return2','cpp-return5','cpp-reference-alias','cpp-distinct-objects'):
                folder = root/'extra'/case/mode/'observed'
                claim = obj(folder/'result.json')
                assert claim['raw'][0]==digest(folder/'analysis-manifest.json')
                assert not claim['assessment']['wrong']
                n += claim['gaps'].get('assignment_location_semantics',0)
            counts[mode]=n
        versions.append(dict(stage=label,engine=obj(root/'values.json')['engine'],assignmentGaps=counts))
    return versions


def csv_data(rows):
    output = io.StringIO()
    writer = csv.DictWriter(output,list(rows[0].keys()),lineterminator='\n')
    writer.writeheader()
    for row in rows:
        writer.writerow({k:json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':'))
                         if isinstance(v,(dict,list)) else v for k,v in row.items()})
    return output.getvalue()


def reconstruct(directory, engine, deep):
    bank = open_bank(directory)
    original = open_archive(BUNDLE)
    versions, meta = version_checks(directory,bank,original,engine)
    print('Verified sources, tests and build version',meta['after'],flush=True)
    stats, units, lines, misses = structural_checks.rebuild(bank,original,open_archive(HEADERS))
    print('Compared',len(units),'units and',len(lines),'distinct header lines',flush=True)
    values, table = behavior_checks.rebuild(bank,versions,original,deep)
    print('Observed',values['all'],flush=True)
    summary = dict(metadata=meta,structure=stats,readouts=values,
                   iterations=intermediate(directory,bank),
                   regression=regression_sets.verify(directory/'regression.tar.xz'))
    if (directory/'cache-check.tar.xz').exists():
        summary['cacheCheck']=cache_pair.verify(directory/'cache-check.tar.xz',bank/'jolt')
    return {'summary.json':json.dumps(summary,indent=2,ensure_ascii=False,sort_keys=True)+'\n',
            'units.csv':csv_data(units),'values.csv':csv_data(table),'header-lines.csv':csv_data(lines),
            'main-misses.csv':csv_data(misses) if misses else 'project,file,kind,line,detail\n'}


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--directory',type=Path,default=DEST)
    p.add_argument('--engine',type=Path)
    p.add_argument('--write',action='store_true')
    p.add_argument('--quick',action='store_true')
    args = p.parse_args()
    assert not (args.quick and args.write)
    result = reconstruct(args.directory,args.engine,not args.quick)
    for filename, text in result.items():
        path = args.directory.parent/filename
        if args.write:
            path.write_text(text)
        else:
            assert path.read_bytes()==text.encode(),filename
    print('Checked',len(result),'derived files')
