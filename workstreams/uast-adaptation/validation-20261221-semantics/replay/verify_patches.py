"""Reconstruct three Engine source snapshots in isolation. Never touch the checkout."""
import argparse
import io
import os
from pathlib import Path
import subprocess
import tarfile
from tempfile import TemporaryDirectory

from protocol import CHECKPOINT, FINAL, OLD, PREVIOUS, ROOT, digest, obj, sig


def verify(engine):
    evidence = ROOT / 'evidence'
    tests = obj(evidence / 'tests.json')
    stages = [
        ('before', PREVIOUS / 'evidence/changes.patch', 'beforePatch', OLD),
        ('checkpoint', evidence / 'checkpoint.patch', 'checkpointPatch', CHECKPOINT),
        ('engine', evidence / 'changes.patch', 'patch', FINAL),
    ]

    def git(*args):
        return subprocess.check_output(['git', '-C', str(engine), *args])

    base = tests['base']
    assert git('rev-parse', '--verify', base + '^{commit}').decode().strip() == base
    paths = git('ls-tree', '-r', '--name-only', '-z', base, '--', 'src', 'test').decode().split('\0')
    files = [name for name in paths if (name.startswith('src/') and name.endswith('.ts'))
             or name in tests['files']]
    assert files
    pristine = git('archive', '--format=tar', base, '--', *files)
    extractor = 'native/clang-extractor/build/yasa-clang-extractor'
    for label, patch, key, expected in stages:
        assert tests[label] == expected and digest(patch) == tests[key]
        with TemporaryDirectory(prefix='yasa-source-') as folder:
            root = Path(folder).resolve()
            with tarfile.open(fileobj=io.BytesIO(pristine)) as content:
                content.extractall(root, filter='data')
            # TMPDIR can itself be inside a repository. Hide its Git metadata.
            env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
            env['GIT_CEILING_DIRECTORIES'] = str(root.parent)
            for flags in (['--check'], []):
                subprocess.run(['git', 'apply', '--no-index', '--whitespace=error', *flags, str(patch)],
                               check=True, cwd=root, env=env)
            tree = {str(p.relative_to(root)): digest(p) for p in (root/'src').rglob('*.ts')}
            # This verifies the source given the recorded binary. score.py --engine
            # separately checks the installed binary and the live checkout.
            tree[extractor] = tests['extractor']
            assert sig(tree) == expected, label
            if label == 'engine':
                for rel, stamp in tests['files'].items():
                    assert digest(root/rel) == stamp, rel
            print(label, len(tree)-1, 'TS sources, recorded extractor,', expected)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with Python assertions enabled')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--engine', type=Path, default=Path('engine'))
    verify(parser.parse_args().engine.resolve())
