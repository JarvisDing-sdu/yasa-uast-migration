"""Validate that the correspondence check detects mistaken same-name links and lost occurrences."""
from pathlib import Path
from tempfile import TemporaryDirectory
from collections import Counter
import json,os,shutil,subprocess
from events import D,ROOT,kind,pos,name
from locals import extract,local_usage,signature

if not __debug__:raise RuntimeError('enable assertions')
with TemporaryDirectory(dir=D) as tmp:
    directory=Path(tmp)
    file=directory/'scope-check.c'
    shutil.copy(Path(__file__).with_name(file.name),file)
    row=dict(file=str(file),directory=tmp,arguments=[os.environ['CC'],'-std=c11','-c',str(file)])
    _,raw=extract(('example',row))
    want=Counter((fn,*event) for fn,seq in raw['records'].items() for event in seq)
    assert want==Counter({('compute','parameter',5,'value/4'):2,('compute','parameter',11,'value/4'):1,
                          ('compute','local',7,'acc/5'):1,('compute','local',8,'acc/5'):1,
                          ('compute','local',9,'acc/5'):1,('compute','local',9,'value/7'):1,
                          ('compute','local',11,'acc/5'):1})
    db=directory/'compile_commands.json'
    db.write_text(json.dumps([row]))
    report=directory/'tree.json'
    args=['node','--import','tsx','src/main.ts','--language','c-cpp','--sourcePath',str(file),
          '--compileCommands',str(db),'--dumpAST','--report',str(report)]
    subprocess.run(args,cwd=ROOT/'engine',check=True,capture_output=True)
    t=json.loads(report.read_bytes())
    def check():return local_usage(t,str(file))[1]
    assert check()==want
    refs=[n for n in kind(t,'Identifier') if name(n)=='value' and n['_meta']['clang']['kind']=='DeclRefExpr']
    use,=[n for n in refs if pos(n)[1]==9]
    param,=[n for n in refs if pos(n)[1]==11]
    key='clangDeclarationId'
    assert use['_meta'][key]!=param['_meta'][key]
    use['_meta'][key]=param['_meta'][key]
    wrong_object=check()
    assert sum(wrong_object.values())==sum(want.values()) and wrong_object!=want
    t=json.loads(report.read_bytes())
    pair=[n for n in kind(t,'Identifier') if name(n)=='value' and pos(n)[1]==5]
    assert len(pair)==2
    del pair[1]['_meta'][key]
    missing=check()
    assert sum(missing.values())+1==sum(want.values()) and missing!=want
    print('original',signature(want),'matched',sum(want.values()))
    print('reassigned',signature(wrong_object),'rejected')
    print('missing one reference',signature(missing),'rejected')
