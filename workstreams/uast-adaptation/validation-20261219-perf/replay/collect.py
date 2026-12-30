"""Create a small evidence archive. Full roots and project repositories stay outside git."""
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys

if not __debug__:
    raise RuntimeError('Run without -O')
D = Path(os.environ['D']).resolve()
ROOT = Path(os.environ['ROOT']).resolve()
base = Path(__file__).parent.resolve()
out = base.parent / 'evidence'
out.mkdir(exist_ok=True)
archive = out / 'records.zip'
OLD = 'haru xlsx recast zxing geographic taglib bullet'.split()
NEW = 'webp spatial flatbuffers'.split()
RESERVE = 'opus benchmark poco'.split()
FRESH = 'yaml abseil draco zstd'.split()
EXTRA = 'libzip brotli libzmq ebml glslang'.split()
EARLIER = OLD+NEW+RESERVE+FRESH
FURTHER = 'imath capnp geos zng'.split()

# All patches in this archive are relative to the same engine commit.
RUNS = {
    'before': ('baseline', OLD), 'optimized': ('fast', OLD),
    'matrix': ('matrix',['bullet']), 'dev0': ('baseline',NEW),
    'devPerf': ('fast',NEW), 'dev1': ('key',NEW),
    'width': ('width',['recast','spatial']), 'field': ('field',['geographic','taglib','zxing']),
    'final': ('final', OLD+NEW), 'lazy': ('lazy',['geographic','bullet']),
    'overload': ('overload',['bullet']), 'specialization': ('specialization',['bullet','geographic','spatial']),
    'default': ('default',['flatbuffers']), 'static': ('static',['geographic']),
    'release': ('release',OLD+NEW), 'record': ('record',['xlsx']), 'group': ('group',OLD+NEW),
    'template-order': ('template-order',['zxing']), 'qualified': ('qualified',['bullet']),
    'candidate': ('candidate',OLD+NEW), 'heldout': ('candidate',RESERVE),
    'latest': ('latest',OLD+NEW+RESERVE), 'fresh': ('latest',FRESH),
    'bound': ('bound',['poco','abseil']), 'switch': ('switch',['poco','abseil']),
    'strong': ('strong',['draco']), 'keyed': ('keyed',['draco']),
    'stable': ('keyed',EARLIER), 'independent': ('keyed',EXTRA),
    'extent': ('extent',['opus']), 'suspended': ('suspended',['zxing','abseil']),
    'closure': ('closure',['zxing']),
    'quality': ('quality','zxing abseil draco opus yaml zstd'.split()),
    'qualitydev': ('quality','haru xlsx webp recast geographic spatial taglib flatbuffers bullet benchmark poco'.split()),
    'qualityextra': ('quality',EXTRA),
    'unseen': ('proper',['imath','capnp']), 'fargeo': ('proper',['geos']),
    'options': ('isa',['zng']), 'element': ('element',['spatial','zxing','geos']),
    'ordered': ('ordered',['capnp','geos']),
    **{key:(key,['capnp']) for key in ('ctoronly','pragma','operators','instances','links','traits','location','folds')},
    'checkedvector': ('checkedvector',['zxing']),
    'cproof': ('checkedvector','haru xlsx webp opus zstd libzip brotli zng'.split()),
    'postfix': ('postfix',['zstd','capnp']),
    'mapbase': ('postfix',['glslang']),
    **{s:(s,['glslang']) for s in ('mapkeys','override','hidden')},
    'nested': ('nested',['xlsx','glslang','capnp']),
    'anonymous': ('anonymous','brotli xlsx haru webp opus zstd libzip zng'.split()),
    'packid': ('packid',['capnp','glslang']),
    'external': ('external','webp xlsx libzip haru brotli zstd zng opus'.split()),
    'matched': ('matched','webp libzip xlsx haru zng opus zstd brotli'.split()),
}

def digest(data):
    return hashlib.sha256(data).hexdigest()

def command(*args):
    return subprocess.check_output(args, text=True, stderr=subprocess.STDOUT).splitlines()[0]

def compact(obj):
    return json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(',', ':'))

def put(z, filename, value):
    text = (value.read_text(errors='replace') if isinstance(value,Path) else
            value if isinstance(value,str) else compact(value))
    for src,dest in ((str(D),'/tmp/yasa-run'), (str(ROOT),'/workspace')):
        text = text.replace(json.dumps(src)[1:-1],dest).replace(src,dest)
    # Include untouched replay scripts in the zip. The filter itself should not
    # match the literal text of its own source when packaging this file.
    users = '/' + 'home/'
    text = re.sub(users + r'[^/\s"]+/', '/user/', text)
    assert users not in text, filename
    assert filename not in z.namelist()
    z.writestr(filename, text)
    return digest(text.encode())

def summary(z, run, project):
    d = D/run/project
    def get(suffix):
        path = d.with_suffix(suffix)
        if path.exists():return json.loads(path.read_bytes())
        from compression import zstd
        return json.loads(zstd.decompress(d.with_suffix(suffix+'.zst').read_bytes()))
    info = get('.out')
    audit = get('.audit.json')
    hashes = get('.hashes.json')
    manifest = json.loads((d/'manifest.json').read_bytes())
    rows = manifest['results']
    records = D/(project+'-build')/'compile_commands.json'
    db = digest(records.read_bytes())
    assert db == d.with_suffix('.db.sha').read_text().split()[0]
    assert audit['inputs_verified'] == len(hashes) == info['verified_roots'] == len(rows) == len(json.loads(records.read_text()))
    assert not info['issues'] and info['syntax_diagnostics']==0 and audit['assertions']
    assert set(hashes)=={r['entryId'] for r in rows}
    prefix = f'{run}/{project}'
    put(z,prefix+'/manifest.json',manifest)
    put(z,prefix+'/hashes.json',hashes)
    put(z,prefix+'/strict.json',info)
    if d.with_suffix('.packed.json').exists():
        packed=json.loads(d.with_suffix('.packed.json').read_bytes())
        assert set(packed)==set(hashes)
        assert all(packed[k]['bytes']==hashes[k]['bytes'] for k in hashes)
        put(z,prefix+'/packed.json',packed)
    for key in ['calls','definitions','source_sites']:
        if key in audit:
            audit[key+'_sha256'] = digest(compact(audit.pop(key)).encode())
    put(z,prefix+'/audit.json',audit)
    times = Counter()
    for r in rows:
        times.update(r.get('timings',{}))
    return dict(entries=len(rows),files=len({r['sourceFile'] for r in rows}),
                language=Counter(r['language'] for r in rows),
                roots=info['verified_roots'],partial=info['statuses'].get('partial_conversion',0),
                syntax=info['syntax_diagnostics'],native=info['actual_frontends'].get('native',0),
                diagnostics=info['conversion_occurrences'],total=sum(info['conversion_occurrences'].values()),
                strict_exit=int(d.with_suffix('.strict.code').read_text()),
                clang_inputs_sha256=db,assertions=audit['assertions'],stage_ms_or_units=dict(times),
                wall_s=float(d.with_suffix('.time').read_text()),bytes=sum(a['bytes'] for a in hashes.values()),
                calls=audit['counts'].get('CallExpression',0),functions=audit['counts'].get('FunctionDefinition',0))

def collect():
    env = dict(date_utc=datetime.now(timezone.utc).isoformat(timespec='seconds'),
               node=command('node','-v'), cmake=command('cmake','--version'), ninja=command('ninja','--version'),
               clang=command(os.environ['CC'],'--version'),target=command(os.environ['CC'],'-dumpmachine'),
               kernel=command('uname','-srmo'), cpu=next((s.split(':')[-1].strip() for s in
               Path('/proc/cpuinfo').read_text().splitlines() if s.startswith('model name')), None),
               engine=command('git','-C',str(ROOT/'engine'),'rev-parse','HEAD'),
               uast=command('git','-C',str(ROOT/'uast'),'rev-parse','HEAD'),
               workspace=command('git','-C',str(ROOT),'rev-parse','HEAD'),workers=4,
               helpers={}, patches={},db_original_sha256={})
    results={'environment':env,'rounds':{},'snapshots':{},'rejected':{}}
    with ZipFile(archive.with_suffix('.tmp'),'w',ZIP_DEFLATED,compresslevel=6) as z:
        for name in ['native-original','native-final',*(f.name for f in sorted(D.glob('native-v*')) if f.is_dir())]:
            for build in ['build','local']:
                exe=D/name/'clang-extractor'/build/'yasa-clang-extractor'
                if exe.exists():
                    env['helpers'][name+'/'+build]=digest(exe.read_bytes())
        for p in sorted(D.glob('*.patch')):
            sha=put(z,'patches/'+p.name,p)
            assert sha==digest(p.read_bytes()),p
            env['patches'][p.name]=sha
        for p in EARLIER+EXTRA+FURTHER:
            db = D/(p+'-build')/'compile_commands.json'
            env['db_original_sha256'][p]=digest(db.read_bytes())
            exported=put(z,'inputs/'+p+'.json',db)
            # The original key includes the machine's absolute directories. Store
            # its correspondence to each redacted input row in database order.
            identifiers=[]
            for row in json.loads(db.read_bytes()):
                argv=row.get('arguments') or shlex.split(row['command'])
                identifiers.append(digest(compact([row['directory'],row['file'],argv]).encode()))
            assert len(set(identifiers))==len(identifiers)
            put(z,'inputs/'+p+'.ids.json',dict(redacted_sha256=exported,ids=identifiers))
        for p in [*(f.name for f in sorted(D.glob('*.sha'))),'dev-build.original','benchmark-first.build','benchmark.build',
                  'holdout-2.log','holdout-3.log','build-native.sh','order.log','order/results.json',
                  'check-order.cjs','pch/proof.json','matrix/bullet.grid.json','dev1/mapped.json',
                  'contract/initial.py','diag-id.cjs']:
            if (D/p).exists():
                put(z,'evidence/'+p,D/p)
        for p in sorted((D/'pch').glob('*/results.json')):
            put(z,'evidence/'+str(p.relative_to(D)),p)
        for p in sorted((D/'facts').glob('*.txt')):
            put(z,'clang/'+p.name,p)
        for p in sorted(D.glob('*.log')):
            if re.match(r'(?:matrix-|key-|cast-|order-|width-|field-|test-transfer-|parser|prove-|verify-|values-|tests-|.*-hash\.|.*-native\.|pch-eq\.|.*-green\.|.*-red\.|final-|review-|lazy-|overload-|specialization-|default-|static-|compact-|projected-|release-|record-|group-|template-order-|signed-|qualified-|candidate-|bench-|heldout-|types-|expression-)',p.name):
                put(z,'logs/'+p.name,p)
        for run,(patch,projects) in RUNS.items():
            assert patch+'.patch' in env['patches']
            results['snapshots'][run]=patch+'.patch'
            put(z,run+'/mapper.sha',D/run/'mapper.sha')
            results['rounds'][run]={p:summary(z,run,p) for p in projects}
        # First signed-index trial used mixed backends. Keep the failure visible
        # without calling it a valid all-native measurement.
        audit=json.loads((D/'signed/bullet.audit.json').read_bytes())
        assert audit['accepted'] is False and not audit['assertions']
        results['rejected']['signed/bullet']=audit
        for f in ('bullet.audit.json','bullet/manifest.json','bullet.hashes.json','bullet.out',
                  'bullet.time','bullet.db.sha','mapper.sha'):
            put(z,'rejected/signed/'+f,D/'signed'/f)
        rejected=json.loads((D/'unseen/zng/manifest.json').read_bytes())
        codes=Counter(r['exitCode'] for r in rejected['results'])
        assert codes=={0:35,2:13}
        results['rejected']['unseen/zng']={'completed':codes[0], 'failed':codes[2], 'patch':'proper.patch'}
        for f in ('zng/manifest.json','zng.db.sha','zng.log','zng.time','zng.packed.json'):
            put(z,'rejected/unseen/'+f,D/'unseen'/f)
        for script in sorted(base.rglob('*')):
            if script.is_file() and script.suffix in ('.py','.cjs','.sh','.md','.txt','.cpp','.c'):
                put(z,'replay/'+script.relative_to(base).as_posix(),script)
        for filename in ['independent-directory/libzip.out','independent-quota/brotli/manifest.json',
                         'independent-quota/brotli.log','build-reproduction.log']:
            put(z,'evidence/'+filename,D/filename)
        for f in sorted((D/'next').iterdir()):
            if not f.is_file() or f.stat().st_size>500_000 or f.name.endswith('-raw.json'):continue
            if (f.suffix in ('.log','.sha','.json','.ll') or f.name in
                ('initial-build.sh','initial-fresh.py','second-build.sh')):
                put(z,'next/'+f.name,f)
        for name in ['formal','observation','review','events','event-operations','methods','method-details','method-bindings',
                     'method-calls','call-receivers','call-checked','symbols','resolved','selected','atomics','locals','fields','layouts']:
            if (D/name).is_dir():
                for f in sorted((D/name).rglob('*')):
                    if f.is_file() and f.suffix in ('.json','.log','.txt','.sha','.md','.csv'):
                        put(z,f.relative_to(D).as_posix(),f)
        put(z,'results.json', results)
    with ZipFile(archive.with_suffix('.tmp')) as z:
        assert z.testzip() is None
    archive.with_suffix('.tmp').replace(archive)
    (out/'results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
    (out/'SHA256SUMS').write_text(''.join(digest(p.read_bytes())+'  '+p.name+'\n' for p in [archive,out/'results.json']))
    print(archive.name, archive.stat().st_size,'bytes',digest(archive.read_bytes()),len(results['rounds']),'rounds')

if __name__=='__main__':
    collect()
