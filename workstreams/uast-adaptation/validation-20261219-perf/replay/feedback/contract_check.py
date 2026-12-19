"""Check an individual source selection without changing any project."""
import json, subprocess, sys, traceback
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from check_projects import D, ROOT, entry_id
from feedback.fresh import FRESH
from feedback.independent import INDEPENDENT
FRESH.update(INDEPENDENT)


def check(label, selected):
    errors = []
    dest = D/'next'/('sample-'+label)
    dest.mkdir(exist_ok=True)
    for p in selected:
        file, contract = FRESH[p]
        out = dest/(p+'.json')
        source = D/p/file
        database = D/(p+'-build/compile_commands.json')
        row, = [r for r in json.loads(database.read_bytes()) if r['file']==str(source)]
        if not out.exists():
            subprocess.run(['node','--import','tsx','src/main.ts','--language','c-cpp','--dumpAST',
                '--sourcePath',str(source),'--compileCommands',str(database),'--report',str(out)],
                cwd=ROOT/'engine',check=True)
        t=json.loads(out.read_bytes())
        assert t['type']=='CompileUnit' and t['_meta']['compilerDump']['entryId']==entry_id(row)
        try:
            print(p,contract(t,source),flush=True)
        except Exception:
            errors.append(p)
            traceback.print_exc()
    assert not errors,errors

if __name__ == '__main__':
    check(sys.argv[1],sys.argv[2:] or list(FRESH))
