"""Cross-check the archived records. Does not require the original source directories."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import zipfile

if not __debug__:
    raise RuntimeError("Run without -O")
root = Path(__file__).resolve().parents[1]
data = json.loads((root / 'results.json').read_text())
evidence = root / 'evidence'
assert sha256((evidence / 'engine.patch').read_bytes()).hexdigest() == data['final_patch_sha256']
totals = {r: Counter() for r in data['rounds']}
with zipfile.ZipFile(evidence / 'manifests-and-assertions.zip') as z:
    assert z.testzip() is None
    for name, project in data['projects'].items():
        db = z.read(name + '-build/compile_commands.json')
        inputs = Counter(row['file'] for row in json.loads(db))
        previous = None
        for r, expected in project['rounds'].items():
            base = r + '/' + name
            manifest = json.loads(z.read(base + '/manifest.json'))
            rows = manifest['results']
            audit = json.loads(z.read(base + '.audit.json'))
            result = json.loads(z.read(base + '.strict.json'))
            assert sha256(db).hexdigest() == project['published_db_sha256']
            assert expected['db_sha256'] == z.read(base + '.db.sha').decode().split()[0]
            assert Counter(row['sourceFile'] for row in rows) == inputs
            assert len(rows) == len({row['entryId'] for row in rows}) == manifest['total'] == manifest['completed']
            assert result['issues'] == [] and all(row['exitCode'] == 0 and row['output'] for row in rows)
            assert audit['single_and_bulk'] and audit['assertions'] == expected['single_and_bulk_assertions']
            assert audit['inputs_verified'] == result['verified_roots'] == len(rows)
            assert Counter(row['frontend']['actual'] for row in rows) == expected['actual_frontends']
            assert Counter(row['status'] for row in rows) == result['statuses']
            reasons = Counter()
            for row in rows:
                reasons.update(row['conversionDiagnostics'])
            assert reasons == expected['by_reason'] == result['conversion_occurrences']
            partial = sum(row['status'] == 'partial_conversion' for row in rows)
            assert expected['strict_exit'] == (3 if partial or reasons else 0)
            counts = dict(units=len(rows), verified=result['verified_roots'],
                          syntax=sum(row['diagnostics'] for row in rows), partial_units=partial,
                          conversion_occurrences=sum(reasons.values()),
                          calls=sum(audit['calls'].values()), definitions=sum(audit['definitions'].values()))
            assert all(expected[k] == v for k, v in counts.items())
            assert counts['syntax'] == result['syntax_diagnostics'] == 0
            totals[r].update(counts)
            if previous:
                assert previous['calls'] == audit['calls'] and previous['definitions'] == audit['definitions']
            previous = audit
        print(name, 'verified')
for r, summary in totals.items():
    assert summary == data['rounds'][r]['totals']
    print(r, dict(summary))
