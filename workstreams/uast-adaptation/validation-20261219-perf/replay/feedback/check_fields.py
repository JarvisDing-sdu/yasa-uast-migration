"""Positive and deliberately altered member-access checks. Does not run the input program."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json,os,shutil,subprocess
from events import D,ROOT,kind,pos,name
from fields import review,extract

if not __debug__:raise RuntimeError('enable assertions')
with TemporaryDirectory(dir=D) as tmp:
    directory=Path(tmp)
    file=directory/'field-check.c'
    shutil.copy(Path(__file__).with_name(file.name),file)
    row=dict(file=str(file),directory=tmp,arguments=[os.environ['CC'],'-std=c11','-c',str(file)])
    _,raw=extract(('example',row))
    db=directory/'compile_commands.json'
    db.write_text(json.dumps([row]))
    report=directory/'tree.json'
    args=['node','--import','tsx','src/main.ts','--language','c-cpp','--sourcePath',str(file),
          '--compileCommands',str(db),'--dumpAST','--report',str(report)]
    subprocess.run(args,cwd=ROOT/'engine',check=True,capture_output=True)
    def load():return json.loads(report.read_bytes())
    def members(tree,label):return [m for m in kind(tree,'MemberAccess') if name(m['property'])==label]
    def check(tree):
        r=review(raw,tree,str(file))
        assert r['want']==7 and not r['external']
        print(r['got'],r['match'])
        return r['match']
    assert check(load())==[7]*5
    t=load()
    key='clangDeclarationId'
    # The walker may enumerate the two members in either order.
    keys=[n['property']['_meta'] for n in members(t,'key')]
    first=keys[0]
    second=next(k for k in keys if k[key]!=first[key])
    first[key]=second[key]
    assert check(t)==[7,7,7,6,6]
    t=load()
    arrow=members(t,'a')[0]
    assert arrow['_meta'].pop('pointer') is True
    assert check(t)==[6]*5
    t=load()
    members(t,'a')[0]['_meta']['clang']['kind']='invalid'
    assert check(t)==[6]*5
    print('Wrong same-name declaration, pointer form, and missing occurrence rejected')
