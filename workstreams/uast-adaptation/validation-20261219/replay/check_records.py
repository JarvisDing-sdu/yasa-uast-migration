"""Recount the published evidence without source checkouts or generated trees."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import zipfile

if not __debug__:
    raise RuntimeError('Use Python without -O')
here = Path(__file__).resolve().parent
directory = here.parent/'evidence'
report = json.loads((directory/'results.json').read_text())
archive = directory/'records.zip'
assert sha256(archive.read_bytes()).hexdigest() == report['archive_sha256']
assert sha256((here/'witnesses.py').read_bytes()).hexdigest() == report['witnesses_sha256']
sources = {p:(repo,version,digest) for p,repo,version,digest in
           (line.split() for line in (here/'sources.txt').read_text().splitlines())}
assert set(sources) == set(report['projects'])
totals = Counter()
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    assert sha256(z.read('engine.patch')).hexdigest() == report['engine_patch_sha256']
    assert b'114 passing' in z.read('checks/suite.log') and b'4 passing' in z.read('checks/neutral.log')
    assert json.loads(z.read('checks/comparison.json')) == report['comparison']
    for p, data in report['projects'].items():
        assert sources[p] == (data['repository'],data['tag'],data['source_sha256'])
        db = z.read('inputs/'+p+'.json')
        assert sha256(db).hexdigest() == data['published_db_sha256']
        expected = Counter(r['file'] for r in json.loads(db))
        snapshots = {}
        for r, outcome in data['runs'].items():
            base = r+'/'+p+'/'
            manifest = json.loads(z.read(base+'manifest.json'))
            rows = manifest['results']
            strict = json.loads(z.read(base+'strict.json'))
            audit = json.loads(z.read(base+'audit.json'))
            assert Counter(row['sourceFile'] for row in rows) == expected
            assert len(rows) == len({row['entryId'] for row in rows}) == len({row['output'] for row in rows})
            assert len(rows) == strict['verified_roots'] == outcome['verified'] == audit['inputs_verified']
            assert len(rows) == manifest['completed'] == manifest['total'] == strict['expected']
            assert all(row['diagnostics']==row['exitCode']==0 and row['output'] for row in rows)
            assert strict['syntax_diagnostics'] == outcome['syntax'] == 0 and not strict['issues']
            assert Counter(row['frontend']['actual'] for row in rows) == outcome['frontend'] == {'native':len(rows)}
            assert Counter(row['language'] for row in rows) == outcome['languages']
            assert audit['single_and_bulk'] and audit['assertions']==outcome['functions_checked']
            assert sum(audit['calls'].values()) == outcome['calls']
            assert sum(audit['definitions'].values()) == outcome['definitions']
            reasons = Counter()
            for row in rows:
                reasons.update(row['conversionDiagnostics'])
                assert row['status']==('partial_conversion' if row['conversionDiagnostics'] else 'no_syntax_errors')
                if r=='after':
                    totals[row['language']] += 1
                    if row['conversionDiagnostics']:
                        totals[row['language']+' partial'] += 1
            assert reasons == outcome['diagnostics'] == strict['conversion_occurrences']
            assert sum(reasons.values())==outcome['conversion_total']
            assert sum(row['status']=='partial_conversion' for row in rows)==outcome['partial']
            assert outcome['strict_exit'] == (3 if outcome['partial'] else 0)
            snapshots[r] = (audit, {row['entryId']:row['sourceFile'] for row in rows})
            print(p,r,len(rows),'verified, partial',outcome['partial'],'diagnostics',sum(reasons.values()))
        if 'before' in snapshots:
            a,files = snapshots['before']
            b,files2 = snapshots['after']
            assert files==files2 and a['definitions']==b['definitions']
            assert data['runs']['before']['commands_sha256']==data['runs']['after']['commands_sha256']
            diff = report['comparison'][p]
            assert sum(diff['locations'].values())==sum(diff['checked'].values())
            assert diff['files_and_lines']==len(diff['locations'])
            lost = Counter(a['calls'])-Counter(b['calls'])
            added = Counter(b['calls'])-Counter(a['calls'])
            assert sum(lost.values()) == diff['renamed'] and not diff['missing_calls']
            for key,n in lost.items():
                assert key.endswith(('/Matrix.h|78|_','/Matrix.h|86|_'))
                replacement = key[:-1]+'operator()'
                assert added[replacement] == n
                del added[replacement]
            assert Counter(k.split('|')[-1] for k in added.elements())==diff['extra_calls']
            totals['extra calls'] += sum(added.values())
print(dict(totals))
