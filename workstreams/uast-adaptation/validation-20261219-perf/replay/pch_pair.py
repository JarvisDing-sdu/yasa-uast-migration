"""Force both cache orders using the original pair of compilation records."""
from check_projects import *

def pair(label, engine):
    root = D / 'pch' / label
    root.mkdir(parents=True, exist_ok=False)
    records = json.loads((D/'spatial-build/compile_commands.json').read_text())
    results = []
    for i, names in enumerate((('Region','SpatialIndexImpl'),('SpatialIndexImpl','Region'))):
        run = root / str(i)
        db = root / (str(i) + '.json')
        selected = [next(r for r in records if r['file'].endswith('/spatialindex/'+f+'.cc')) for f in names]
        db.write_text(json.dumps(selected))
        command = ['node','--import','tsx','src/main.ts','--language','c-cpp','--sourcePath',str(D/'spatial'),
                   '--compileCommands',str(db),'--dumpAllAST','--report',str(run),'--workerCount','1']
        subprocess.run(command,cwd=engine,check=True)
        rows = json.loads((run/'manifest.json').read_text())['results']
        assert len(rows)==2
        for row in rows:
            assert row['exitCode']==row['diagnostics']==0 and row['frontend']['actual']=='native'
            record, = [r for r in selected if entry_id(r)==row['entryId']]
            tree=json.loads((run/row['output']).read_bytes())
            verify_input(tree,row,record,db)
            name=Path(row['sourceFile']).stem
            cached=row['timings'].get('expandedPchUnits',0)
            order=[]
            for n in tree['body']:
                if n['type']=='ClassDefinition' and n['id']['name'] in ('Point','Region','LineSegment'):
                    order.append([n['id']['name'],[pos(c)[1] for c in n['body'] if c['type']=='VariableDeclaration' or c['type']=='Noop']])
                if n.get('_meta',{}).get('clangTemplate',{}).get('name')=='PoolPointer':
                    order.append(n.get('id',{}).get('name',n['type']))
            results.append(dict(name=name,round=i,cached=cached,order=order,entry=row['entryId']))
            print(label,i,name,cached,order[:10],flush=True)
    (root/'results.json').write_text(json.dumps(results))

if __name__=='__main__':
    pair(sys.argv[1], Path(sys.argv[2]))
