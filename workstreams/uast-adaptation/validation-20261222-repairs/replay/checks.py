"""Recheck the preceding suites plus the cases directly affected by these changes."""
import argparse
from pathlib import Path
import os
import re
import shutil
import subprocess
from benchmark import AFTER, PRIOR, sig, signature, digest, obj, save, require_space

previous = obj(PRIOR.parents[1]/'validation-20261221-semantics'/'evidence/tests.json')
groups = dict(
    semantics = previous['groups'][0]['files']+['test/c-family/analyzer/test-c-bounded-storage.ts'],
    frontend = previous['groups'][1]['files']+['test/c-family/parser/test-compiler-dump.ts',
        'test/c-family/parser/test-source-map.ts', 'test/c-family/parser/test-preprocess.ts',
        'test/c-family/parser/test-clang-preamble.ts', 'test/c-family/parser/test-native-contract.ts'],
    mixed = ['test/c-family/analyzer/test-mixed-regressions.ts','test/c-family/analyzer/test-review-regressions.ts'],
    cpp = ['test/c-family/analyzer/test-cpp.ts'],
)
assert len({path for batch in groups.values() for path in batch}) == sum(map(len,groups.values()))


def check(work, engine, name):
    require_space(work)
    assert sig(signature(engine)) == AFTER
    folder = work/'suites'
    folder.mkdir(exist_ok=True)
    files = groups.get(name,[])
    command = ['npm','run','typecheck'] if name=='types' else [
        'node_modules/.bin/mocha','--require','tsx/cjs','--timeout','300000','--reporter','dot',*files]
    assert name=='types' or files
    checks = {f:digest(engine/f) for f in files}
    log = folder/(name+'.log')
    helper = engine/'native/clang-extractor/build/yasa-clang-extractor'
    env = dict(os.environ,TMPDIR=str(work),YASA_NATIVE_TEST_HELPER=str(helper),
               YASA_NATIVE_TEST_CLANGXX=shutil.which('clang++'),
               YASA_TEST_CLANG_COMPILER=shutil.which('clang'))
    auxiliary = {}
    if name == 'frontend':
        plugin = Path(env['YASA_TEST_CLANG_PLUGIN'])
        driver = plugin.parent/'yasa-clang-driver'
        auxiliary = {p.name:digest(p) for p in (driver,plugin)}
        assert auxiliary[plugin.name] == 'fad4ef7afa9c7964ffd6da546945bef6122418eb95b44a5957c26c0ab1bd9777'
    with log.open('wb') as fp:
        r = subprocess.run(command,cwd=engine,stdout=fp,stderr=subprocess.STDOUT,env=env,timeout=3000)
    assert {f:digest(engine/f) for f in files} == checks and sig(signature(engine)) == AFTER
    rows = {}
    for count, status in re.findall(r'^\s+(\d+) (passing|pending|failing)\b',log.read_text(errors='replace'),re.M):
        rows[status] = int(count)
    record = dict(engine=AFTER, command=command, files=checks, auxiliary=auxiliary,
                  helper=digest(helper), exit=r.returncode, counts=rows,sha256=digest(log))
    save(folder/(name+'.json'),record)
    print(name,r.returncode,rows,flush=True)
    if r.returncode or not (name=='types' or rows.get('passing')):
        raise SystemExit(log.read_text(errors='replace')[-1200:])


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('names',nargs='+',choices=['types',*groups])
    p.add_argument('--engine',type=Path,default=Path('engine'))
    args = p.parse_args()
    for k in args.names:
        check(args.work.resolve(),args.engine.resolve(),k)
