"""Exercise the Skill's inventory gates with artificial, local manifests."""
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

script = Path(sys.argv[1]).resolve() / 'scripts/check_dump.py'

def check(directory, status, errors, tree_errors, expected, options=('--strict',)):
    reasons = {'unresolved_example': 1} if status == 'partial_conversion' else {}
    identity = dict(entryId='sample', sourceFile='sample.c', status=status, backend='clang')
    meta = dict(compilerDump=identity, parseErrors=[{}] * tree_errors,
                clangBackend=dict(status='partial' if reasons else 'converted', unsupported=reasons))
    (directory / 'unit.json').write_text(json.dumps(dict(type='CompileUnit', _meta=meta)))
    row = dict(**identity, diagnostics=errors, output='unit.json', exitCode=0, conversionDiagnostics=reasons)
    path = directory / 'manifest.json'
    path.write_text(json.dumps(dict(total=1, completed=1, results=[row])))
    run = subprocess.run([sys.executable, str(script), str(path), '--expected', '1', *options],
                         text=True, capture_output=True)
    if run.returncode != expected:
        raise AssertionError((status, run.returncode, run.stdout, run.stderr))
    print(status, errors, tree_errors, options, 'exit', run.returncode)

with TemporaryDirectory() as temp:
    d = Path(temp)
    check(d, 'no_syntax_errors', 0, 0, 0)
    check(d, 'partial_conversion', 0, 0, 3)
    check(d, 'partial_conversion', 0, 0, 0, ())
    check(d, 'syntax_errors', 1, 1, 1)
    check(d, 'syntax_errors', 0, 0, 1, ())
    check(d, 'no_syntax_errors', 0, 1, 1)
    check(d, 'no_syntax_errors', 0, 0, 2, ('--strict','--manifest-only'))
