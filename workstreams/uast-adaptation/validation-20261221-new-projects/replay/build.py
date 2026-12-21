"""Rebuild one of the six named library targets using a verified upstream release."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile

HERE = Path(__file__).resolve().parent
PROJECTS = json.loads((HERE/'projects.json').read_text())
DEFAULTS = ['CMAKE_BUILD_TYPE=Release', 'CMAKE_EXPORT_COMPILE_COMMANDS=ON',
            'CMAKE_POLICY_VERSION_MINIMUM=3.5', 'CMAKE_DISABLE_PRECOMPILE_HEADERS=ON',
            'FETCHCONTENT_FULLY_DISCONNECTED=ON']


def digest(path):
    if hasattr(path, 'bank'):
        return hashlib.sha256(path.read_bytes()).hexdigest()
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def save(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')


def require_space(path):
    if shutil.disk_usage(path).free < 2100 * 1024**2:
        raise OSError('Less than 2100 MiB free. Stop before generating more data.')


def extract(work, name):
    recipe = PROJECTS[name]
    archive = work/(name+'.tar.gz')
    if digest(archive) != recipe['sha256']:
        raise ValueError(f'Archive digest mismatch for {name}')
    folder = work/'srcset'/name
    src = folder/'src'
    folder.mkdir(parents=True, exist_ok=True)
    if not src.is_dir():
        with tarfile.open(archive, 'r:gz') as tf:
            members = tf.getmembers()
            assert len({Path(m.name).parts[0] for m in members}) == 1
            tf.extractall(folder, filter='data')
            (folder/Path(members[0].name).parts[0]).rename(src)
    return folder


def build(work, name, jobs):
    require_space(work)
    recipe = PROJECTS[name]
    folder = extract(work, name)
    root = folder/'src'
    output = folder/'out'
    if output.exists():
        raise FileExistsError(f'Please choose a fresh build directory: {output}')
    output.mkdir()
    env = dict(os.environ, CC=shutil.which('clang'), CXX=shutil.which('clang++'), TMPDIR=str(work))
    commands = [
        ['cmake', '-S', str(root/recipe['cmake']), '-B', str(output), '-G', 'Ninja',
         *['-D'+flag for flag in DEFAULTS + recipe['flags']]],
        ['cmake', '--build', str(output), '--target', recipe['target'], '--parallel', str(jobs)],
    ]
    receipt = dict(name=name, recipe=recipe, commands=commands, compiler=env['CC'], cxx=env['CXX'],
                   versions={exe: subprocess.check_output([exe, '--version'], text=True).splitlines()[0]
                             for exe in ('cmake','ninja','clang','clang++','node','python3')}, phases=[])
    for cmd, label in zip(commands, ('configure', 'build')):
        require_space(work)
        log = folder/(label+'.log')
        with log.open('wb') as f:
            result = subprocess.run(cmd, cwd=folder, env=env, stdout=f, stderr=subprocess.STDOUT, timeout=3600)
        receipt['phases'].append(dict(stage=label, exit=result.returncode, log=digest(log)))
        save(folder/'build.json', receipt)
        print(name, label, result.returncode, flush=True)
        if result.returncode:
            raise RuntimeError(f'Inspect {log}')
    return receipt


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('work',type=Path)
    ap.add_argument('name',choices=PROJECTS)
    ap.add_argument('--jobs',type=int,choices=range(1,9),default=4)
    a=ap.parse_args()
    build(a.work.resolve(),a.name,a.jobs)
