"""Archive the receipts only. Excludes project checkouts, object files and executable binaries."""
import argparse
from pathlib import Path
import subprocess
from scope import HERE, ADAPTATION, PLAN, FINAL, sig, signature, digest, obj
from protocol import Pack, open_archive, numeric, previous
from comparison import compare

BUNDLE=HERE.parent/'evidence'/'measurements.tar.xz'


def pack(work,engine,output):
    if output.exists():
        raise FileExistsError(output)
    bank=Pack()
    manifest=signature(engine)
    assert sig(manifest)==FINAL
    def git(path):
        return subprocess.check_output(['git','-C',str(path),'rev-parse','HEAD'],text=True).strip()
    with_patch=ADAPTATION/'validation-20261221-semantics/evidence/changes.patch'
    worker=work/('observer-'+FINAL[:12])
    assert (worker/numeric.observer).read_text()==previous.checked_observer()
    bank.dump('versions.json',dict(engine_base=git(engine),uast=git(engine.parent/'uast'),
        project=git(engine.parent),sources=manifest,engine=FINAL,previous_patch=digest(with_patch),
        plan=digest(HERE/'plan.json'),releases=digest(HERE/'projects.json')))
    bank.add('worker.ts',engine/numeric.worker)
    bank.add('instrument.ts',worker/numeric.worker)
    bank.add('observer.cjs',worker/numeric.observer)
    receipts=work/'receipts'
    for src in sorted(receipts.rglob('*')):
        assert not src.is_symlink()
        if not src.is_file() or src.name.startswith('interrupted-'):continue
        assert src.suffix in ('.cpp','.c','.h','.json','.txt','.zst','.patch','.tsv','.jsonl','.log')
        bank.include(receipts,src)
    for name in PLAN:
        base=receipts/name
        # Candidate version has separate receipts and does not replace the release manifest.
        if name=='jolt':compare(engine,work,name,True)
        assert (base/'anchor/batch.json.zst').is_file()
    original=work/'openal-original'
    if original.exists():
        for n in ['build.json','configure.log','build.log']:
            bank.add('earlier/openal/'+n,original/n)
    for name in ('frozen','export-fourth','export-compat','single-second','batch-retry','resume','single-assimp',
                 'finish-reviews','retry-openal','single-retry','single-jolt','census-c','census-cpp',
                 'samples','observe-first','controls','assimp-headers','focus-final','id-full'):
        if (work/(name+'.log')).is_file():
            bank.add('run-logs/'+name+'.log',work/(name+'.log'))
    bank.save(output)
    assert obj(open_archive(output)/'versions.json')['engine']==FINAL


if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('work',type=Path)
    ap.add_argument('--engine',type=Path,default=Path('engine'))
    a=ap.parse_args()
    pack(a.work.resolve(),a.engine.resolve(),a.work.resolve()/'measurements.tar.xz')
