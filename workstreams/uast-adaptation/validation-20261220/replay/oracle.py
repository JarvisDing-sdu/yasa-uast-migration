"""Build only the reviewed, self-contained value samples in the engine tests."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib, json, os, subprocess, sys

if not __debug__:
    raise RuntimeError('run without -O')
cases = ['named-pointer-view', 'vector-method-reference', 'displaced-reference', 'inherited-array-view',
         'pointer-cursor-c', 'pointer-cursor-cpp', 'pointer-copy-c', 'pointer-copy-cpp',
         'pointer-shift-c', 'pointer-shift-cpp', 'pointer-loop-c', 'pointer-loop-cpp',
         'pointer-address-c', 'pointer-address-cpp', 'shifted-window', 'boolean-slots',
         'element-binding', 'accessor-binding', 'pointer-back-c', 'pointer-back-cpp', 'own-field-view']
header = """#include <stdio.h>
static char token;
static char *mark_value(void) { return &token; }
static void observe_value(const char *p) { putchar(p == &token ? '1' : p == NULL ? '0' : '?'); }
"""
def sample(text, name):
    start = "checkValueFlow('" + name + "', " + chr(96)
    if name.startswith('pointer-'):
        start = "checkValueFlow('" + name.rsplit('-', 1)[0] + "-' + cpp, " + chr(96)
    assert text.count(start) == 1
    body = text.split(start)[1].split(chr(96))[0]
    assert '$'+'{' not in body
    lines = [s.strip() for s in body.splitlines() if 'observe_value(' in s]
    assert lines and all(s.endswith(('// marked','// clear')) for s in lines)
    return header + body + '\n', ''.join('1' if s.endswith('// marked') else '0' for s in lines)

if __name__ == '__main__':
    tests = Path(os.environ['ROOT']) / 'engine/test/c-family/analyzer/test-clang-engine.ts'
    result = {}
    with TemporaryDirectory() as name:
        root = Path(name)
        for case in cases:
            code, expected = sample(tests.read_text(), case)
            c = case.endswith('-c')
            source = root / (case + ('.c' if c else '.cpp'))
            source.write_text(code)
            outcomes = []
            for opt in ['-O0','-O2']:
                cmd = [os.environ['CC' if c else 'CXX'], '-std=c11' if c else '-std=c++17', opt, source.name, '-o',case]
                subprocess.run(cmd, cwd=root, check=True, timeout=45)
                actual = subprocess.check_output([root/case], cwd=root, text=True, timeout=5)
                assert actual == expected, (case,actual,expected)
                outcomes.append(actual)
            result[case] = dict(sha256=hashlib.sha256(source.read_bytes()).hexdigest(), expected=expected, compiled=outcomes)
    print(json.dumps(result, indent=2))
