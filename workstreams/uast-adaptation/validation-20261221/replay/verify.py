"""Offline reconstruction and deterministic publication of the array access study."""
import argparse
import json
from pathlib import Path
import sys

import measurements
import snapshots
import check_values
from history import history, regression
from project_check import project_checks
from readback import here,obj,digest
from receipts import open_archive,header_checks

root=here.parent
index=root/'SHA256SUMS'


def prior_dependencies():
    # Record the particular earlier experiments and scorer modules we reuse.
    paths={Path(module.__file__).resolve() for module in tuple(sys.modules.values()) if getattr(module,'__file__',None)}
    base=root.parent
    paths={f for f in paths if f.is_relative_to(base) and not f.is_relative_to(root) and f.suffix=='.py'}
    refs=base/'validation-20261220-references'
    paths.update(refs/'opensubdiv/evidence'/name for name in ['engine.json','changes.patch','regression.tar.xz',
                                                            'r8.tar.xz','permutation.tar.xz','projects.tar.xz'])
    paths.update(refs/'evidence'/name for name in ['summary.json','final.tar.xz'])
    # Some files are read by name (including the two JS observers), not
    # imported. Include the pinned inputs of the legacy regression as well.
    old=open_archive(snapshots.folder('r10')/'regression.tar.xz')
    for name,expected in obj(old/'dependencies.json').items():
        target=(base/name).resolve()
        assert target.is_relative_to(base) and digest(target)==expected
        paths.add(target)
    return {str(f.relative_to(base)):digest(f) for f in sorted(paths)}


def rebuild(engine=None):
    versions=snapshots.check(engine)
    print('Reading matched observations and controls',flush=True)
    rows,cases,scores=measurements.readings()
    print('Replayed',len(cases),'programs and',len(rows),'positions',flush=True)
    reports={}
    for r in measurements.versions[1:]:
        folder=snapshots.folder(r)
        code=obj(folder/'engine.json')
        legacy=history(folder,code)
        tests=regression(folder,code)
        headers=header_checks(open_archive(folder/'headers.tar.xz'),snapshots.VERSIONS[r])
        assert headers==100
        report=dict(history=legacy,regression=tests,opensubdiv_positions=headers)
        if r!='r13':
            dumps=open_archive(folder/'trees.tar.xz')
            report['abi']=check_values.layouts(dumps,r)
            report['individual']=check_values.dump_cases(open_archive(folder/'cases.tar.xz'),dumps,r)
            report['projects']=project_checks(folder,r)
        else:
            report['individual']=scores['final152']['dumps']
        reports[r]=report
        print(r,tests['tests'], 'legacy',tests['programs'],'+',legacy['pairs']//2,flush=True)
    breakdown,units=measurements.diagnostics(snapshots.folder('r12'))
    impact=reports['r12']['projects']['integer_types']['totals']
    assert impact==dict(checked=472,touched=435,count=312593,annotation_bytes=7265844)
    assert sum(row['occurrences'] for row in breakdown.values())==reports['r12']['projects']['totals']['diagnostics']
    summary=dict(snapshots=versions,measurements=scores,rounds=reports,r12_diagnostics=breakdown,
                 previous_inputs=prior_dependencies())
    return summary,rows,cases,units


def entries():
    files=sorted(f for f in root.rglob('*') if f.is_file() and
                 (f.parts[-1] in ('readings.csv','summary.json','units.csv','readings.html')
                  or f.is_relative_to(root/'evidence')
                  or (f.is_relative_to(here) and f.suffix in ('.py','.html','.js','.css'))))
    return ''.join(digest(f)+'  '+str(f.relative_to(root))+'\n' for f in files)


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--engine',type=Path,help='also compare every TypeScript source, native extractor and current patch')
    cli.add_argument('--patches',action='store_true',help='reconstruct each overlay from the base commit; requires --engine')
    cli.add_argument('--write',action='store_true',help='publish derived tables from the pinned archives')
    args=cli.parse_args()
    if not __debug__:raise SystemExit('Enable assertions')
    if args.patches and not args.engine:cli.error('--patches requires --engine')
    if not args.write:
        assert index.read_text()==entries(),'archive, table, or script differs from SHA256SUMS'
    if args.patches:
        print('Reconstructed',', '.join(snapshots.reconstruct(args.engine.resolve())),flush=True)
    summary,rows,cases,units=rebuild(args.engine.resolve() if args.engine else None)
    from view import render
    files={'summary.json':json.dumps(summary,ensure_ascii=False,sort_keys=True,indent=2)+'\n',
           'readings.csv':measurements.site_table(rows),'units.csv':units,'readings.html':render(rows,cases)}
    for name,expected in files.items():
        dest=root/name
        if args.write:dest.write_text(expected,encoding='utf-8')
        assert dest.read_bytes()==expected.encode('utf-8'),name
    if args.write:index.write_text(entries(),encoding='utf-8')
    assert index.read_text()==entries()
    print('Verified',len(index.read_text().splitlines()),'files, 472 project entries, 57 scoring controls,',
          summary['measurements']['final152']['all']['after'],'correct final readings')


if __name__=='__main__':
    main()
