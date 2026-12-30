"""Build the portable read-only example viewer from the same checked observations as the CSV."""
import json,sys
from pathlib import Path
from reference import here
from recheck import obj
import catalog

def render(suites):
    output=[]
    root=suites[0]
    for row,files in catalog.library(*suites):
        g,case,mode=(row[k] for k in ['group','case','mode'])
        text={k:p.read_text().splitlines() for k,p in files.items()}
        main,=[k for k in text if k in ('main.c','main.cpp')]
        fields=[]
        if mode=='marker':
            rec=obj(root/g/'plan.json')['cases'][case]
            locations=[[i] for i in rec['sites']]
            values=list(row['reference'])
            before=list(row['before'])
            current=list(row['native'])
            if g=='headers':fields=rec['members']
        elif mode=='fields':
            rec=obj(suites[-1]/'twins/plan.json')['cases'][case]
            locations=[[i,j] for i,_,j,_ in rec['pairs']]
            values=json.loads(row['reference'])
            before=[]
            current=json.loads(row['native'])
        else:
            values=json.loads(row['reference'])
            locations=[[v[0]] for v in values]
            before=json.loads(row['before'])
            current=json.loads(row['native'])
        assert len(locations)==len(values)==row['checks'] and current==values
        assert row['native']==row['cli']
        for where in locations:
            for i in where:assert 'observe_' in text[main][i-1]
        for field,line in fields:assert text['cells.hpp'][line-1].strip()
        output.append(dict(group=g,name=case,lang=row['language'],mode=mode,main=main,files=text,
                           positions=locations,reference=values,base=before,now=current,fields=fields))
    assert len(output)==len(set(v['name'] for v in output))
    template=(here/'viewer.template.html').read_text()
    raw=json.dumps(output,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    assert template.count('@@CASES@@')==1
    return template.replace('@@CASES@@',raw).encode()

if __name__=='__main__':
    dest=Path(sys.argv[1])
    dest.write_bytes(render(catalog.suites(catalog.primary())))
    print(dest.name,dest.stat().st_size,'bytes')
