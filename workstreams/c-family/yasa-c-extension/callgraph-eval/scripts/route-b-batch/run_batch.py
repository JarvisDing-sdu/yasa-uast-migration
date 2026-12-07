#!/usr/bin/env python3

"""Run YASA route B on the local C projects and score against CodeGraph.



The driver is benchmark-only. It creates one build profile per project, invokes

the existing official c-family CLI, stages source/header files for CodeGraph,

and calls evaluate_route_b.py for the common gold/prediction scoring.

"""

import argparse

import hashlib

import json

import os

import re

import shlex

import shutil

import subprocess

import sys

import time

from pathlib import Path, PurePosixPath



ROOT = Path(r'D:\yasa_new\benchmark\projects')

OUT = Path(r'D:\yasa_new\benchmark\callgraph-eval-20261206\batch-20261206')

ENGINE_WIN = Path(r'D:\yasa_new\yasa-uast-migration\engine')

ENGINE_WSL = '/mnt/d/yasa_new/yasa-uast-migration/engine'

EVALUATOR = Path(r'D:\yasa_new\benchmark\callgraph-eval-20261206\libuv\evaluate_route_b.py')

CLANG_BIN = '/home/xzg/tools/llvm/LLVM-23.1.5-Linux-X64/bin'

CODEGRAPH = '/mnt/d/yasa_new/tools/codegraph/codegraph-linux-x64/bin/codegraph'



PROJECTS = {

    'cjson': (ROOT / 'cjson', ROOT / 'cjson' / 'cmake-build' / 'compile_commands.json'),

    'jansson': (ROOT / 'jansson', Path('/home/xzg/work/yasa-bench/jansson/build/compile_commands.json')),

    'libarchive': (ROOT / 'libarchive', ROOT / 'libarchive' / 'cmake-build' / 'compile_commands.json'),

    'libevent': (ROOT / 'libevent', ROOT / 'libevent' / 'cmake-build' / 'compile_commands.json'),

    'libgit2': (ROOT / 'libgit2', ROOT / 'libgit2' / 'cmake-build' / 'compile_commands.json'),

    'libpng': (ROOT / 'libpng', Path('/home/xzg/work/yasa-bench/libpng/build/compile_commands.json')),

    'lz4': (ROOT / 'lz4', Path('/home/xzg/work/yasa-bench/lz4/build/compile_commands.json')),

    'mosquitto': (ROOT / 'mosquitto', ROOT / 'mosquitto' / 'cmake-build' / 'compile_commands.json'),

    'zlib': (ROOT / 'zlib', Path('/home/xzg/work/yasa-bench/zlib/build/compile_commands.json')),

    'c-ares': (ROOT / 'c-ares', ROOT / 'c-ares' / 'cmake-build' / 'compile_commands.json'),

    'libcoap': (ROOT / 'libcoap', ROOT / 'libcoap' / 'cmake-build' / 'compile_commands.json'),

    'libjpeg-turbo': (ROOT / 'libjpeg-turbo', ROOT / 'libjpeg-turbo' / 'cmake-build' / 'compile_commands.json'),

    'libmdbx': (ROOT / 'libmdbx', ROOT / 'libmdbx' / 'cmake-build' / 'compile_commands.json'),

    'libsrtp': (ROOT / 'libsrtp', ROOT / 'libsrtp' / 'cmake-build' / 'compile_commands.json'),

    'libssh2': (ROOT / 'libssh2', ROOT / 'libssh2' / 'cmake-build' / 'compile_commands.json'),

    'libuv': (ROOT / 'libuv', ROOT / 'libuv' / 'cmake-build-callgraph' / 'compile_commands.json'),

    'libxml2': (ROOT / 'libxml2', ROOT / 'libxml2' / 'cmake-build' / 'compile_commands.json'),

    'mbedtls': (ROOT / 'mbedtls', ROOT / 'mbedtls' / 'cmake-build' / 'compile_commands.json'),

    'nghttp2': (ROOT / 'nghttp2', ROOT / 'nghttp2' / 'cmake-build' / 'compile_commands.json'),

    'nng': (ROOT / 'nng', ROOT / 'nng' / 'cmake-build' / 'compile_commands.json'),

}



PROJECT_CHUNKS = {
    'libarchive': 32,
    'libgit2': 48,
    'c-ares': 32,
    'libjpeg-turbo': 32,
    'libxml2': 16,
    'mbedtls': 32,
    'libevent': 1,
}

PROJECT_INCLUDE = {

    'libmdbx': lambda rel: rel == 'mdbx.c',

    'libarchive': lambda rel: rel.startswith('libarchive/'),

    'libgit2': lambda rel: rel.startswith('src/'),

    'c-ares': lambda rel: rel.startswith('src/lib/'),

    'libjpeg-turbo': lambda rel: rel.startswith('src/') or rel.startswith('simd/'),

}



EXCLUDE_PARTS = {

    'test', 'tests', 'testing', 'example', 'examples', 'doc', 'docs',

    'bench', 'benchmark', 'benchmarks', 'fuzz', 'fuzzing', 'sample', 'samples',

    'demo', 'demos', 'third_party', 'third-party', 'tools', 'apps', 'programs',

}





def wsl_path(path):

    text = str(path).replace('\\', '/')

    if re.match(r'^[A-Za-z]:/', text):

        return '/mnt/' + text[0].lower() + '/' + text[3:]

    return text





def win_path_from_unix(path):

    text = str(path).replace('\\', '/')

    if text.startswith('/mnt/d/'):

        return Path('D:/' + text[len('/mnt/d/'):])

    if text.startswith('D:/'):

        return Path(text)

    return None





def read_db(db):

    text_path = str(db).replace('\\', '/')

    if text_path.startswith('/home/'):

        result = subprocess.run(['wsl.exe', '-e', 'bash', '-c', 'cat ' + shlex.quote(text_path)], capture_output=True, text=True)

        if result.returncode:

            raise RuntimeError(result.stderr)

        return json.loads(result.stdout)

    return json.loads(Path(text_path).read_text())





def argv_of(entry):

    return entry.get('arguments') or shlex.split(entry['command'])





def source_rel(entry, source_unix):

    file = str(entry['file']).replace('\\', '/')

    prefix = source_unix.rstrip('/') + '/'

    if file.startswith(prefix):

        return file[len(prefix):]

    return None





def selected_entries(entries, source_unix, project):

    selected = []

    seen = set()

    include = PROJECT_INCLUDE.get(project)

    for entry in entries:

        rel = source_rel(entry, source_unix)

        if not rel or Path(rel).suffix.lower() not in ('.c', '.cc', '.cpp', '.cxx'):

            continue

        if include and not include(rel):

            continue

        parts = PurePosixPath(rel).parts

        if any(part.lower() in EXCLUDE_PARTS for part in parts):

            continue

        key = str(entry['file']).replace('\\', '/')

        if key in seen:

            continue

        seen.add(key)

        selected.append(entry)

    return selected





def entry_id(entry):

    payload = [entry['directory'], entry['file'], argv_of(entry)]

    return hashlib.sha256(json.dumps(payload, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest()





def write_profile(name, entries, project_dir):
    chunk = PROJECT_CHUNKS.get(name, 0)
    units = []
    for index, entry in enumerate(entries):
        domain = name if not chunk else f'{name}-{index // chunk + 1}'
        units.append({'entryId': entry_id(entry), 'domainId': domain})
    profile = {
        'version': 1,
        'profileId': name,
        'units': units,
    }
    path = project_dir / 'build-profile.json'
    path.write_text(json.dumps(profile, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return path





def run_wsl(command, log_file, timeout=3600):

    log_file.parent.mkdir(parents=True, exist_ok=True)

    started = time.monotonic()

    result = subprocess.run(['wsl.exe', '-e', 'bash', '-c', command], capture_output=True, text=True, timeout=timeout)

    elapsed = time.monotonic() - started

    log_file.write_text(result.stdout + result.stderr, encoding='utf-8', errors='replace')

    return result.returncode, elapsed, result.stdout + result.stderr





def parse_time(path):

    if not path.exists():

        return {}

    text = path.read_text(errors='replace')

    out = {}

    m = re.search(r'Elapsed \(wall clock\) time \(h:mm:ss or m:ss\): (.+)', text)

    if m: out['wall'] = m.group(1).strip()

    m = re.search(r'Maximum resident set size \(kbytes\): (\d+)', text)

    if m: out['max_rss_kb'] = int(m.group(1))

    m = re.search(r'Percent of CPU this job got: (\d+)%', text)

    if m: out['cpu_percent'] = int(m.group(1))

    return out





def stage_sources(source_win, entries, project_dir):

    stage = project_dir / 'codegraph-source'

    if stage.exists():

        shutil.rmtree(stage)

    for entry in entries:

        file = win_path_from_unix(entry['file'])

        if file is None or file.is_symlink() or not file.exists():

            continue

        rel = file.relative_to(source_win)

        dest = stage / rel

        dest.parent.mkdir(parents=True, exist_ok=True)

        shutil.copy2(file, dest)

    for walk_root, dirs, files in os.walk(source_win, followlinks=False, onerror=lambda _error: None):
        dirs[:] = [
            name for name in dirs
            if name.lower() not in EXCLUDE_PARTS and not os.path.islink(os.path.join(walk_root, name))
        ]
        for filename in files:
            if Path(filename).suffix.lower() not in ('.h', '.hh', '.hpp', '.hxx'):
                continue
            file = Path(walk_root) / filename
            try:
                if file.is_symlink() or not file.is_file():
                    continue
            except OSError:
                continue
            rel = file.relative_to(source_win)
            dest = stage / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            try:
                shutil.copy2(file, dest)
            except OSError:
                continue

    return stage





def run_project(name):

    source_win, db_path = PROJECTS[name]

    project_dir = OUT / name

    project_dir.mkdir(parents=True, exist_ok=True)

    entries = read_db(db_path)

    selected = selected_entries(entries, wsl_path(source_win), name)

    if not selected:

        raise RuntimeError('no C/C++ translation units selected')

    profile = write_profile(name, selected, project_dir)

    report = project_dir / 'yasa-report'

    if report.exists():

        shutil.rmtree(report)

    db_arg = wsl_path(db_path)

    cmd = (

        f'export PATH={CLANG_BIN}:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin; '

        f'cd {ENGINE_WSL}; '

        f'/usr/bin/time -v node dist/main.js --sourcePath {shlex.quote(wsl_path(source_win))} '

        f'--language c-cpp --compileCommands {shlex.quote(db_arg)} '

        f'--buildProfile {shlex.quote(wsl_path(profile))} --astBackend clang --workerCount 4 '

        f'--callgraphOnly --dumpAllCG --report {shlex.quote(wsl_path(report))} '

        f'> {shlex.quote(wsl_path(project_dir / "yasa.log"))} '

        f'2> {shlex.quote(wsl_path(project_dir / "yasa-time.txt"))}'

    )

    yasa_exit, yasa_elapsed, _ = run_wsl(cmd, project_dir / 'yasa-driver.log')

    stage = stage_sources(source_win, selected, project_dir)

    if not stage.exists() or not any(stage.iterdir()):

        raise RuntimeError('CodeGraph staging produced no files')

    cg_cmd = (

        f'export CODEGRAPH_TELEMETRY=0 DO_NOT_TRACK=1 CODEGRAPH_NO_DAEMON=1; '

        f'/usr/bin/time -v {CODEGRAPH} init --yes {shlex.quote(wsl_path(stage))} '

        f'> {shlex.quote(wsl_path(project_dir / "codegraph.log"))} '

        f'2> {shlex.quote(wsl_path(project_dir / "codegraph-time.txt"))}'

    )

    cg_exit, cg_elapsed, _ = run_wsl(cg_cmd, project_dir / 'codegraph-driver.log')

    cg_db = stage / '.codegraph-wsl' / 'codegraph.db'

    evaluation = project_dir / 'evaluation.json'

    eval_cmd = [

        sys.executable, str(EVALUATOR),

        '--root', wsl_path(source_win),

        '--report', str(report),

        '--codegraph', str(cg_db),

        '--output', str(evaluation),

    ]

    eval_result = subprocess.run(eval_cmd, capture_output=True, text=True)

    record = {

        'project': name,

        'source_root': str(source_win),

        'compile_database': str(db_path),

        'selected_translation_units': len(selected),

        'domains': len({unit['domainId'] for unit in json.loads(profile.read_text(encoding='utf-8'))['units']}),

        'yasa_exit': yasa_exit,

        'yasa_elapsed_seconds': round(yasa_elapsed, 3),

        'yasa_time': parse_time(project_dir / 'yasa-time.txt'),

        'codegraph_exit': cg_exit,

        'codegraph_elapsed_seconds': round(cg_elapsed, 3),

        'codegraph_time': parse_time(project_dir / 'codegraph-time.txt'),

        'codegraph_db_exists': cg_db.exists(),

        'evaluation_exit': eval_result.returncode,

        'evaluation_stdout': eval_result.stdout,

        'evaluation_stderr': eval_result.stderr,

    }

    if evaluation.exists():

        record['evaluation'] = json.loads(evaluation.read_text())

    (project_dir / 'run.json').write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n')

    print(json.dumps({k: record.get(k) for k in ('project', 'selected_translation_units', 'yasa_exit', 'codegraph_exit', 'evaluation_exit')}, ensure_ascii=False), flush=True)

    return record





def save_merged_summary(records):

    path = OUT / 'batch-summary.json'

    merged = {}

    if path.exists():

        try:
            existing = json.loads(path.read_text(encoding='utf-8'))
        except UnicodeDecodeError:
            existing = json.loads(path.read_text(encoding='gbk'))

        for record in existing:

            if record.get('project'):

                merged[record['project']] = record

    for record in records:

        if record.get('project'):

            merged[record['project']] = record

    ordered = [merged[name] for name in PROJECTS if name in merged]

    path.write_text(json.dumps(ordered, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    return ordered





def metric_text(metrics):

    if not metrics:

        return 'n/a'

    return (f"TP={metrics.get('tp')} / FP={metrics.get('fp')} / FN={metrics.get('fn')} / "

            f"P={metrics.get('precision')} / R={metrics.get('recall')} / F1={metrics.get('f1')}")





def render_report(records):

    lines = ['# YASA C/C++ 路线 B 批量评测报告', '',

             '测试范围：本地已有 C/C++ 项目；每项使用官方混合模式入口，`--astBackend clang --callgraphOnly --dumpAllCG`。', '',

             '## 总览', '', '| 项目 | 选中 TU | YASA 退出 | 调用图 gold | YASA P/R/F1 | CodeGraph P/R/F1 | 状态 |',

             '| --- | ---: | ---: | ---: | --- | --- | --- |']

    for record in records:

        project = record.get('project')

        evaluation = record.get('evaluation') or {}

        yasa = evaluation.get('yasa') or {}

        codegraph = evaluation.get('codegraph') or {}

        status = 'complete' if record.get('yasa_exit') == 0 and record.get('evaluation_exit') == 0 else 'failed/partial'

        lines.append(f"| {project} | {record.get('selected_translation_units', 'n/a')} | {record.get('yasa_exit', 'n/a')} | "

                     f"{evaluation.get('benchmark', {}).get('gold_project_pairs', 'n/a')} | "

                     f"{yasa.get('precision', 'n/a')}/{yasa.get('recall', 'n/a')}/{yasa.get('f1', 'n/a')} | "

                     f"{codegraph.get('precision', 'n/a')}/{codegraph.get('recall', 'n/a')}/{codegraph.get('f1', 'n/a')} | {status} |")

    chunked = [str(record.get('project')) for record in records if (record.get('domains') or 1) > 1]
    partial = [str(record.get('project')) for record in records if record.get('yasa_exit') not in (0, None)]
    if chunked:
        lines += [f"> Domain 分块说明：{', '.join(chunked)} 使用多个 domain 以规避单次 worker request 过大；跨 domain 调用边不会进入 worker，因此这些项目的 YASA recall 是下界，不应与单 domain 项目直接比较。", '']
    if partial:
        lines += [f"> 部分转换说明：{', '.join(partial)} 的 YASA 退出码非 0；这些项目有 partial/failed 转换或未完成 domain，报告中的评分只反映实际产出的图。", '']
    lines += ['', '## 分项目结果', '']

    for record in records:

        project = record.get('project')

        lines += [f'### {project}', '']

        if record.get('error'):

            lines += [f"运行失败：`{record['error']}`", '']

            continue

        evaluation = record.get('evaluation') or {}

        benchmark = evaluation.get('benchmark') or {}

        timings = benchmark.get('phase_timings_ms') or {}

        pre = timings.get('precompileUnitTotals') or {}

        conv = timings.get('uastConversionUnitTotals') or {}

        yasa = evaluation.get('yasa') or {}

        codegraph = evaluation.get('codegraph') or {}

        lines += ['#### 2. 预编译与脚本转换', '',

                  '| 阶段 | 数据 |', '| --- | ---: |',

                  f"| 编译单元 | {record.get('selected_translation_units', 'n/a')} |",
                  f"| domain 数 | {record.get('domains') or 1} |",
                  f"| YASA 退出码 | {record.get('yasa_exit', 'n/a')} |",
                  f"| 预编译墙钟 | {timings.get('preprocessMs', 'n/a')} ms |",

                  f"| 依赖快照累计 | {pre.get('dependencySnapshotMs', 'n/a')} ms |",

                  f"| clang -E 累计 | {pre.get('clangPreprocessMs', 'n/a')} ms |",

                  f"| Clang AST JSON 累计 | {pre.get('astDumpMs', 'n/a')} ms |",

                  f"| declaration 读取累计 | {pre.get('declarationReadMs', 'n/a')} ms |",

                  f"| UAST 转换墙钟 | {timings.get('uastConversionMs', 'n/a')} ms |",

                  f"| clang-uast 累计 | {conv.get('clangUastMs', 'n/a')} ms |",

                  f"| 符号绑定累计 | {conv.get('bindSymbolsMs', 'n/a')} ms |",

                  f"| UAST 后处理累计 | {conv.get('processAstMs', 'n/a')} ms |",

                  f"| 函数定义保留 | {benchmark.get('uast_function_occurrences', 'n/a')}/{benchmark.get('function_definition_occurrences', 'n/a')} |",

                  f"| 直接调用保留 | {benchmark.get('uast_direct_call_occurrences', 'n/a')}/{benchmark.get('raw_direct_call_occurrences', 'n/a')} |",

                  '', '#### 3. 调用图能力与准确度', '',

                  f"gold 项目内调用边：{benchmark.get('gold_project_pairs', 'n/a')}", '',

                  f"YASA 原始图：{yasa.get('graph_nodes', 'n/a')} 节点 / {yasa.get('graph_edges', 'n/a')} 边", '',

                  f"YASA 评分：{metric_text(yasa)}", '',

                  '#### 4. CodeGraph 对照', '',

                  f"CodeGraph 索引墙钟：{record.get('codegraph_time', {}).get('wall', 'n/a')}；峰值 RSS：{record.get('codegraph_time', {}).get('max_rss_kb', 'n/a')} KB", '',

                  f"CodeGraph 评分：{metric_text(codegraph)}", '']

    (OUT / 'BATCH_REPORT.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')





def main():

    parser = argparse.ArgumentParser()

    parser.add_argument('--projects', nargs='*', default=list(PROJECTS))

    parser.add_argument('--timeout', type=int, default=3600)

    args = parser.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)

    records = []

    for name in args.projects:

        if name not in PROJECTS:

            print('unknown project', name, file=sys.stderr)

            continue

        try:

            records.append(run_project(name))

        except Exception as error:

            record = {'project': name, 'error': str(error)}

            (OUT / name).mkdir(parents=True, exist_ok=True)

            (OUT / name / 'run.json').write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n')

            records.append(record)

            print(json.dumps(record, ensure_ascii=False), file=sys.stderr, flush=True)

    merged = save_merged_summary(records)

    render_report(merged)

    print(json.dumps({'completed': len(merged), 'summary': str(OUT / 'batch-summary.json'), 'report': str(OUT / 'BATCH_REPORT.md')}, ensure_ascii=False))





if __name__ == '__main__':

    main()