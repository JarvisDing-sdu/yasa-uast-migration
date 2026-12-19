"""Pack only manifests, structural checks and small evidence. Keep full trees in D."""
import hashlib, json, os, subprocess, sys, zipfile
from pathlib import Path
from collections import Counter
from look import D
from witnesses import tests

if not __debug__:
    raise RuntimeError("Use Python without -O")
root = Path(os.environ["ROOT"])
output = Path(sys.argv[1]).resolve()
output.mkdir(parents=True, exist_ok=True)
base = Path(__file__).parent
archive = output/'records.zip'


def digest(b):
    return hashlib.sha256(b).hexdigest()


def scrub(text):
    return text.replace(json.dumps(str(root))[1:-1],'/workspace').replace(str(D),'/tmp/yasa-run').replace(str(root),'/workspace')


def cmd(*args):
    return subprocess.check_output(args, text=True).strip().splitlines()[0]


def put(z, key, data):
    text = scrub(data.read_text() if isinstance(data, Path) else data)
    assert '/home/' not in text
    z.writestr(key, text)
    return digest(text.encode())


def summarize(run, p, z):
    directory = D/run
    file = directory/(p+'.audit.json')
    audit = json.loads(file.read_text())
    strict = json.loads((directory/(p+'.out')).read_text())
    manifest = directory/p/'manifest.json'
    rows = json.loads(manifest.read_text())['results']
    db_digest = (directory/(p+'.db.sha')).read_text().split()[0]
    assert db_digest == digest((D/(p+'-build')/'compile_commands.json').read_bytes())
    assert audit['inputs_verified'] == strict['verified_roots'] == len(rows)
    key = run+'/'+p
    put(z, key+'/manifest.json', manifest)
    put(z, key+'/strict.json', directory/(p+'.out'))
    put(z, key+'/audit.json', file)
    return dict(commands_sha256=db_digest, languages=dict(Counter(i['language'] for i in rows)),
                verified=strict['verified_roots'], syntax=strict['syntax_diagnostics'],
                partial=strict['statuses'].get('partial_conversion',0),
                strict_exit=int((directory/(p+'.strict.code')).read_text()),
                conversion_total=sum(strict['conversion_occurrences'].values()),
                diagnostics=strict['conversion_occurrences'], frontend=strict['actual_frontends'],
                functions_checked=audit['assertions'], calls=sum(audit['calls'].values()),
                definitions=sum(audit['definitions'].values()), source_sites={
                    key:dict(occurrences=sum(cnt.values()),file_line_kind=len(cnt),most_common=Counter(cnt).most_common(2))
                    for key,cnt in audit['source_sites'].items()})


data = dict(experiment='2026-12-19', baseline='c0a789db3c1063a0c91d8bc1862d4f0744ea36c3',
            uast=cmd('git','-C',str(root/'uast'),'rev-parse','HEAD'),
            compiler=cmd('clang','--version'), node=cmd('node','--version'),
            cmake=cmd('cmake','--version'), ninja=cmd('ninja','--version'),
            native_extractor_sha256=digest((root/'engine/native/clang-extractor/build/yasa-clang-extractor').read_bytes()),
            witnesses_sha256=digest((base/'witnesses.py').read_bytes()),
            revisions={},projects={},comparison=json.loads((D/'comparison.json').read_text()))
with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED, compresslevel=7) as z:
    for run, engine in [('before',D/'base-engine'), ('after',root/'engine')]:
        hashes = {}
        for line in (D/run/'mapper.sha').read_text().splitlines():
            value, path = line.split()
            assert digest((engine/path).read_bytes()) == value
            hashes[path] = value
        data['revisions'][run] = hashes
    for line in (base/'sources.txt').read_text().splitlines():
        p,repo,tag,checksum = line.split()
        assert digest((D/(p+'.tar.gz')).read_bytes()) == checksum
        dev = p in ('recast','zxing','geographic')
        db = D/(p+'-build')/'compile_commands.json'
        normalized = put(z, 'inputs/'+p+'.json',db)
        data['projects'][p]=dict(repository=repo, tag=tag, source_sha256=checksum,
            group='development' if dev else 'additional', published_db_sha256=normalized,
            runs={run:summarize(run,p,z) for run in (['before','after'] if dev else ['after'])})
    for f in sorted((D/'facts').glob('*.txt')):
        put(z, 'clang/'+f.name, f)
    for f in ('suite.log','neutral.log','types.log','comparison.json'):
        put(z,'checks/'+f,D/f)
    data['engine_patch_sha256'] = put(z,'engine.patch',D/'engine.patch')
data['archive_sha256'] = digest(archive.read_bytes())
(output/'results.json').write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n')
print('Saved',archive.name,archive.stat().st_size,'bytes')
