"""Handle real header entry points while requiring all reads originate in main."""
import os
import subprocess
from pathlib import Path
import numeric
from compare import identifiers
from reference import digest, room, save, sha
from recheck import obj, graph_check, tree_check


def inputs(path, name, folder):
    entry = dict(directory=str(path.parent), file=str(path),
                 arguments=['clang++', '-std=c++17', '-c', str(path)])
    save(folder / 'compile_commands.json', [entry])
    save(folder / 'profile.json', dict(version=1, profileId=name,
         units=[dict(entryId=identifiers(entry), domainId=name)]))
    save(folder / 'rules.json', [dict(checkerIds=['taint_flow_c_cpp_input'], sources={}, sinks={})])


def command(src, folder, mode, report):
    extra = ['--nativeExtractor', 'off'] if mode == 'off' else []
    return ['node', '--import', 'tsx', 'src/main.ts', '--language', 'c-cpp',
            '--compileCommands', str(folder / 'compile_commands.json'), '--astBackend', 'clang', *extra,
            '--sourcePath', str(src.parent), '--buildProfile', str(folder / 'profile.json'),
            '--ruleConfigFile', str(folder / 'rules.json'), '--dumpAllCG', '--report', str(report)]


def check_manifest(folder, md, src, name, mode):
    assert md['language'] == 'c-cpp' and md['astBackend'] == 'clang' and md['profileId'] == name
    assert md['nativeExtractor'] == mode
    assert not md['uncoveredSources'] and not md['unselected'] and not md['diagnostics']
    assert md['inputs'] == dict(compileCommands=digest(folder / 'compile_commands.json'),
                                buildProfile=digest(folder / 'profile.json'),
                                ruleConfig=digest(folder / 'rules.json'))
    domain, = md['domains']
    unit, = md['units']
    assert domain['units'] == [unit['unitId']] and domain['domainId'] == unit['domainId'] == name
    assert unit['sourceFile'] == str(src) and unit['language'] == 'cpp'
    assert unit['frontend']['actual'] == ('native' if mode == 'auto' else 'cli')
    assert unit['frontend']['requested'] == mode
    assert type(domain['entryPointCount']) is int and domain['entryPointCount'] > 0
    assert domain['status'] == md['status'] and md['status'] in ('complete', 'partial')
    assert unit['status'] == ('analyzed' if md['status'] == 'complete' else 'partial')
    return unit


def paired(path, name, item, folder, mode, clean, copy):
    room(folder.parent)
    folder.mkdir()
    inputs(path, name, folder)
    for key, target in [('observed', copy), ('control', clean)]:
        dest = folder / key
        dest.mkdir()
        report = dest / 'report'
        trace = dest / 'measure.jsonl'
        env = dict(os.environ)
        env.pop('VALUE_TRACE_FILE', None)
        if key == 'observed':
            env['VALUE_TRACE_FILE'] = str(trace)
        cmd = command(path, folder, mode, report)
        with (dest / 'worker.log').open('x') as log:
            proc = subprocess.run(cmd, cwd=target, env=env, stdout=log, stderr=log, timeout=180)
        save(dest / 'request.json', dict(command=cmd, returncode=proc.returncode))
        assert proc.returncode in (0, 2), (name, mode, key)
        md = obj(report / 'analysis-manifest.json')
        unit = check_manifest(folder, md, path, name, mode)
        tree = obj(report / 'units' / unit['unitId'] / 'uast.json')
        gaps = tree['_meta']['clangBackend']['unsupported']
        tree_check(tree, str(path), gaps)
        assert bool(gaps) == (md['status'] == 'partial')
        graph_check(obj(report / 'callgraph.json'), name, str(path), [n for n, _ in item['expected']], True)
        assert trace.exists() == (key == 'observed')
        if key == 'observed':
            result = numeric.assess(item, numeric.decode(trace), str(path))
            save(dest / 'result.json', result)
            print(mode, name, md['status'], md['domains'][0]['entryPointCount'],
                  [v for _, v in result['actual']], 'ordered', result['ordered'], flush=True)
        assert digest(path) == item['sha']
