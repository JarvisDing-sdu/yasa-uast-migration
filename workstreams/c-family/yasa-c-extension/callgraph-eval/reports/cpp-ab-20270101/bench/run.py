#!/usr/bin/env python3
"""Serial local YASA A/B runs. --pairs is a count, starting at --start."""

import argparse
from collections import Counter, defaultdict
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import threading
from time import perf_counter

WORK = Path(__file__).resolve().parents[1]
REVISIONS = {'A': 'b29dc6f', 'B': 'eceaf8f'}  # Expected, not verified with git.
INTERVAL = 0.1


def local(path):
    path = (WORK / path).resolve()
    if not path.is_relative_to(WORK):
        raise ValueError('path outside work')
    return path


def snapshot(pid):
    data = subprocess.check_output(
        ['/bin/ps', '-axo', 'pid=,ppid=,rss='], stderr=subprocess.DEVNULL, timeout=1
    )
    children = defaultdict(list)
    rss = {}
    for line in data.splitlines():
        child, parent, kib = map(int, line.split())
        children[parent].append(child)
        rss[child] = kib
    if pid not in rss:
        return None
    stack = [pid]
    seen = set()
    while stack:
        child = stack.pop()
        if child not in seen:
            seen.add(child)
            stack.extend(children[child])
    return sum(rss[p] for p in seen) / 1024, len(seen)


def sample(pid, stop, metrics):
    while not stop.is_set():
        tick = perf_counter()
        try:
            point = snapshot(pid)
            if point is not None:
                mib, count = point
                metrics['samples'] += 1
                metrics['peak_rss_mib'] = max(metrics['peak_rss_mib'] or 0, mib)
                metrics['max_processes'] = max(metrics['max_processes'], count)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            metrics['sample_errors'] += 1
            metrics['last_sample_error'] = str(exc)
        stop.wait(max(0, tick + INTERVAL - perf_counter()))


def execute(metrics, stdout, stderr):
    stop = threading.Event()
    start = perf_counter()
    proc = subprocess.Popen(metrics['command'], cwd=metrics['cwd'], stdout=stdout,
                            stderr=stderr, stdin=subprocess.DEVNULL, start_new_session=True)
    sampler = threading.Thread(target=sample, args=(proc.pid, stop, metrics))
    try:
        sampler.start()
        proc.wait(timeout=max(0, start + metrics['timeout_s'] - perf_counter()))
    except subprocess.TimeoutExpired:
        metrics['timed_out'] = True
    finally:
        # Also clean up the session's process group on Ctrl-C, before the next run.
        if proc.returncode is None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
        metrics['elapsed_s'] = perf_counter() - start
        metrics['exit'] = proc.returncode
        stop.set()
        if sampler.ident is not None:
            sampler.join()


def manifest_stats(data, metrics):
    metrics['manifest_status'] = data['status']
    units = data['units']
    states = Counter(u.get('status') or 'unknown' for u in units)
    routes = Counter((u.get('frontend') or {}).get('actual') or 'not-run' for u in units)
    metrics['tu'] = {'total': len(units), 'analyzed': states['analyzed'],
                     'by_status': dict(states), 'frontend_actual': dict(routes)}


def graph_stats(data, metrics):
    domains = []
    for domain in data['domains']:
        graph = domain['graph']
        if not all(isinstance(graph[k], (dict, list)) for k in ('nodes', 'edges')):
            raise ValueError('unexpected graph structure')
        domains.append({'domainId': domain.get('domainId'), 'nodes': len(graph['nodes']),
                        'edges': len(graph['edges'])})
    metrics['graph'] = {'domains': domains, 'nodes': sum(d['nodes'] for d in domains),
                        'edges': sum(d['edges'] for d in domains)}


def collect(report, metrics):
    for name, parse in [('analysis-manifest.json', manifest_stats),
                        ('phase-timings.json', None), ('callgraph.json', graph_stats)]:
        try:
            path = report / name
            if path.is_symlink() or not path.is_file():
                raise ValueError('missing or not a regular report file')
            with path.open(encoding='utf-8') as stream:
                data = json.load(stream)
            if not isinstance(data, dict):
                raise ValueError('expected JSON object')
            if parse is None:
                metrics['phase_timings'] = data
            else:
                parse(data, metrics)
        except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError, MemoryError) as exc:
            metrics['errors'][name] = f'{type(exc).__name__}: {exc}'


def run_one(args, pair, side, folder, inputs, root, input_error):
    # Hashes depend on the exact absolute filename. Use an identical empty
    # path for every run, then archive it without including the rename in timing.
    report = folder.parent / 'active-report'
    report.mkdir()
    command = ['node', '--import', 'tsx', 'src/main.ts', '--language', 'c-cpp',
               '--sourcePath', str(root), '--compileCommands', str(inputs / 'compile_commands.json'),
               '--buildProfile', str(inputs / 'profile.json'), '--astBackend', 'clang',
               '--nativeExtractor', 'required', '--workerCount', str(args.workers)]
    if not args.taint:
        command.append('--callgraphOnly')
    command.extend(['--dumpAllCG', '--report', str(report)])
    metrics = {
        'dataset': args.dataset, 'pair': pair, 'side': side, 'expected_revision': REVISIONS[side],
        'cwd': str(local(WORK / side / 'engine')), 'command': command,
        'timeout_s': args.timeout, 'timed_out': False, 'elapsed_s': None, 'exit': None,
        'sample_interval_s': INTERVAL, 'samples': 0, 'sample_errors': 0, 'max_processes': 0,
        'peak_rss_mib': None, 'rss_note': 'Sampled sum of process-tree RSS (KiB / 1024); shared pages may be counted more than once.',
        'manifest_status': None, 'phase_timings': None, 'tu': None, 'graph': None, 'errors': {},
    }
    print(f'{folder.name} starting', flush=True)
    with (folder / 'stdout.log').open('xb') as stdout, (folder / 'stderr.log').open('xb') as stderr:
        try:
            if input_error:
                metrics['command'] = None
                metrics['errors']['root.txt'] = input_error
            else:
                execute(metrics, stdout, stderr)
        except OSError as exc:
            metrics['errors']['launch'] = str(exc)
        except KeyboardInterrupt:
            metrics['errors']['interrupt'] = 'KeyboardInterrupt'
            raise
        finally:
            collect(report, metrics)
            metrics['archived_report'] = str(folder / 'report')
            report.rename(folder / 'report')
            status = metrics['manifest_status']
            metrics['partial'] = status == 'partial'
            metrics['failed'] = bool(metrics['errors'] or metrics['timed_out'] or
                                     status not in ('complete', 'partial') or metrics['exit'] != (2 if status == 'partial' else 0))
            with (folder / 'metrics.json').open('x', encoding='utf-8') as stream:
                json.dump(metrics, stream, indent=2, ensure_ascii=False)
                stream.write('\n')
    print(f"{folder.name} exit={metrics['exit']} status={status} timeout={metrics['timed_out']} "
          f"samples={metrics['samples']} errors={list(metrics['errors'])}", flush=True)
    return not (metrics['partial'] or metrics['failed'] or not metrics['samples'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset', required=True)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--pairs', type=int, default=5)
    parser.add_argument('--start', type=int, default=1)
    parser.add_argument('--workers', type=int, default=2)
    parser.add_argument('--timeout', type=float, default=600, help='seconds per process')
    parser.add_argument('--taint', action='store_true')
    args = parser.parse_args()
    if min(args.start, args.pairs, args.workers) < 1 or not (0 < args.timeout < math.inf):
        parser.error('start, pairs, workers and timeout must be positive and finite')
    if not args.dataset or args.dataset in ('.', '..') or Path(args.dataset).name != args.dataset:
        parser.error('dataset must be a single directory name')
    try:
        inputs = local(WORK / 'inputs' / args.dataset)
        root = input_error = None
        try:
            root_text = local(inputs / 'root.txt').read_text(encoding='utf-8').strip()
            if not root_text or '\n' in root_text or '\0' in root_text:
                raise ValueError('root.txt must contain one source path')
            root = local(root_text)
            if root == WORK or not root.is_dir():
                raise ValueError('expected a source directory inside work')
        except (OSError, ValueError) as exc:
            input_error = str(exc)
        for name in ('compile_commands.json', 'profile.json'):
            local(inputs / name)
        out = local(args.out)
        if out == WORK or out.relative_to(WORK).parts[0] in ('A', 'B', 'inputs', 'bench'):
            parser.error('use a separate output directory under work, e.g. raw/abseil')
    except (OSError, ValueError) as exc:
        parser.error(str(exc))

    ok = True
    for pair in range(args.start, args.start + args.pairs):
        for side in ('AB' if pair % 2 else 'BA'):
            folder = out / f'{pair:02d}{side}'
            try:
                folder.mkdir(parents=True, exist_ok=False)
            except FileExistsError:
                print(f'Skipping existing {folder}', file=sys.stderr)
                ok = False
                continue
            if not run_one(args, pair, side, folder, inputs, root, input_error):
                ok = False
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
