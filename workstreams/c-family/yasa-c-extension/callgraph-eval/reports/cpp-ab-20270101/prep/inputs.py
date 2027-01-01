from pathlib import Path
import hashlib,json,subprocess
root=Path(__file__).resolve().parents[1]
read_js='require("./src/engine/parser/c-family/compilation-database").readCompilationDatabase(process.argv[1]).then(entries => console.log(JSON.stringify(entries)))'
def save(name,source,rows):
    out=root/'inputs'/name
    out.mkdir(parents=True,exist_ok=True)
    (out/'root.txt').write_text(str(source.relative_to(root))+'\n')
    db=out/'compile_commands.json'
    db.write_text(json.dumps(rows,indent=2,ensure_ascii=False)+'\n')
    def parse(v):
        return json.loads(subprocess.check_output(['node','--import','tsx','-e',read_js,str(db)],cwd=root/v/'engine'))
    a=parse('A')
    assert a==parse('B') and len(rows)==len(a)>0
    (out/'profile.json').write_text(json.dumps(dict(version=1,profileId=name,units=[dict(entryId=x['entryId'],domainId=name) for x in a]),indent=2)+'\n')
    print(name,len(rows),hashlib.sha256(db.read_bytes()).hexdigest(),hashlib.sha256((out/'profile.json').read_bytes()).hexdigest())
if __name__=='__main__':
    for name,target,n in [('jsoncpp','jsoncpp_static',3),('abseil','strings',14)]:
        db=json.loads((root/f'src/build-{name}/compile_commands.json').read_text())
        rows=[r for r in db if f'CMakeFiles/{target}.dir/' in r['output']]
        assert len(rows)==n
        save(name,root/'src'/name,rows)
