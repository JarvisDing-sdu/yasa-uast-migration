"""Compare neutral marker readbacks to the reviewed native samples, retaining partial statuses."""
from pathlib import Path
import json, os, subprocess, sys
from oracle import cases, sample, header
from freeze import D, entry_id, digest

# The uninstantiated template in the inheritance sample is intentionally
# unresolved. Verify its exact residuals independently of the concrete run.
RESIDUAL = {'inherited-array-view': {
    'cpp_baseclass_semantics': 1, 'dependent_parenthesized_initialization': 1,
    'base_or_delegating_constructor': 1, 'dependent_name_resolution': 1,
}}

def matches(r):
    gaps = RESIDUAL.get(r['case'], {})
    return (r['expected'] == r['actual'] and not r['duplicates'] and r['gaps'] == gaps and
            r['status'] == ('partial' if gaps else 'complete'))

def run(engine, root, case, code, marks):
    c = case.endswith('-c')
    out = root / case
    src = out / 'input'
    src.mkdir(parents=True)
    file = src / ('main.c' if c else 'main.cpp')
    body = code[len(header):]
    dec = 'char *mark_value(void); void observe_value(const char *);'
    file.write_text((dec if c else 'extern "C" { ' + dec + ' }') + '\n' + body)
    argv = ['clang' if c else 'clang++', '-std=c11' if c else '-std=c++17','-c',str(file)]
    row = dict(file=str(file),directory=str(src),arguments=argv)
    db, profile, rules = [out/(p+'.json') for p in ['compile_commands','profile','rules']]
    db.write_text(json.dumps([row]))
    profile.write_text(json.dumps(dict(version=1,profileId=case,units=[dict(entryId=entry_id(row),domainId=case)])))
    # Same neutral fixture as checkValueFlow in test-clang-engine.ts.
    rules.write_text(json.dumps([dict(checkerIds=['taint_flow_c_cpp_input'],
       sources=dict(FuncCallReturnValueTaintSource=[dict(fsig='mark_value',values=['0'],kind='C_INPUT')]),
       sinks=dict(FuncCallTaintSink=[dict(fsig='observe_value',args=['0'],attribute='ValueObservation')]))]))
    tree, report = out/'tree.json', out/'results'
    common = ['node','--import','tsx','src/main.ts','--language','c-cpp','--compileCommands',str(db),'--astBackend','clang']
    with (out/'export.log').open('w') as log:
        subprocess.run(common + ['--sourcePath',str(file),'--dumpAST','--report',str(tree)],
                       cwd=engine,stdout=log,stderr=log,timeout=100,check=True)
    doc = json.loads(tree.read_bytes())
    assert doc['type']=='CompileUnit' and not doc['_meta']['parseErrors']
    assert doc['_meta']['compilerDump']['argv']==argv
    with (out/'observe.log').open('w') as log:
        proc = subprocess.run(common + ['--sourcePath',str(src),'--buildProfile',str(profile),
            '--ruleConfigFile',str(rules),'--dumpAllCG','--report',str(report)],
            cwd=engine,stdout=log,stderr=log,timeout=100)
    status = json.loads((report/'analysis-manifest.json').read_bytes())['status']
    assert (proc.returncode,status) in [(0,'complete'),(2,'partial')], case
    rows = json.loads((report/'report.sarif').read_bytes())['runs']
    lines = [r['locations'][0]['physicalLocation']['region']['startLine'] for row in rows for r in row['results']]
    sites = [i for i,s in enumerate(file.read_text().splitlines(),1) if i>1 and 'observe_value(' in s]
    assert len(sites)==len(marks) and set(lines).issubset(sites)
    # Score a source location once and report extra observations separately.
    duplicates = sorted(i for i in set(lines) if lines.count(i)>1)
    actual = ''.join('1' if i in lines else '0' for i in sites)
    return dict(case=case,source=digest(file),observations=sites,expected=marks,actual=actual,status=status,
                raw=sorted(lines),duplicates=duplicates,
                gaps=doc['_meta']['clangBackend']['unsupported'],frontend=doc['_meta']['compilerDump']['frontend']['actual'])

if __name__=='__main__':
    engine = Path(sys.argv[1]).resolve()
    root = D / sys.argv[2]
    assert root.parent==D and root.resolve()==root
    tests = Path(os.environ['ROOT'])/'engine/test/c-family/analyzer/test-clang-engine.ts'
    root.mkdir()
    results=[]
    for case in sys.argv[3:] or cases:
        assert case in cases
        result = run(engine, root, case, *sample(tests.read_text(),case))
        results.append(result)
        print(result,flush=True)
        (root/'results.json').write_text(json.dumps(results,indent=2))
    if not all(map(matches, results)):
        raise SystemExit(3)
