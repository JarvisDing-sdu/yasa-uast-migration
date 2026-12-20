"""A flat per-build index plus a read-only viewer for the frozen examples."""
import csv,io,json,sys
from pathlib import Path
from recheck import obj,groups,baseline,numeric_groups,suite_sources
from final import latest,together,open_archive,folder

def pretty(value):
    if isinstance(value,str):return value
    return json.dumps(value,ensure_ascii=False,separators=(',',':'))

def library(root,visits,grid,paired):
    def listing(group,mode,data,source,old,a,b):
        before={v['case']:v for v in obj(data[0]/old/'results.json')} if old else {}
        after=obj(data[1]/a/'results.json')
        fallback=obj(data[1]/b/'results.json')
        for x,y in zip(after,fallback,strict=True):
            name=x['case']
            assert name==y['case'] and x['expected']==y['expected'] and x['actual']==y['actual']
            row=before.get(name)
            if old:assert row and row['expected']==x['expected']
            expected=x['expected']
            earlier=row['actual'] if row else None
            value=x['actual']
            cli_value=y['actual']
            if mode=='fields':
                def both(raw,kind):
                    return [[s,n] for s,(_,n) in zip(raw[kind],raw['numeric'][kind],strict=True)]
                expected=both(x,'expected')
                value=both(x,'actual')
                cli_value=both(y,'actual')
                assert value==cli_value and expected==both(y,'expected')
            assert expected==value
            source_group='timeline' if mode=='sequence' else group
            item=obj(source/source_group/'plan.json')['cases'][name]
            if mode=='sequence':
                files={'main.'+item['lang']:source/'timeline'/name/('main.'+item['lang'])}
            else:
                files=suite_sources(source_group,source/group,name,item)
                if group=='headers':files['cells.hpp']=source/group/name/'src/cells.hpp'
            yield dict(group=group,case=name,mode=mode,
                       language='+'.join(sorted({Path(f).suffix[1:] for f in files if f.endswith(('.c','.cpp'))})),
                       checks=len(expected),base_run=old or '',base_correct=int(earlier==expected) if old else '',
                       reference=pretty(expected),before=pretty(earlier) if old else '',
                       native=pretty(value),cli=pretty(cli_value)),files
    for i,group in enumerate(groups):
        yield from listing(group,'integer' if group in numeric_groups else 'marker',(root,root),root,
                           baseline[i],latest[0][i],latest[1][i])
    yield from listing('headers','marker',(root,root),root,'header9-auto','header10-auto','header10-off')
    for group,pair in [('visits',visits),('permutations',grid)]:
        yield from listing(group,'sequence',pair,pair[0],'visits0','visits10auto','visits10off')
    yield from listing('twins','fields',(paired,paired),paired,None,'pairs10auto','pairs10off')

def table(suites):
    rows=[row for row,_ in library(*suites)]
    assert len(rows)==len(set((r['group'],r['case']) for r in rows))
    out=io.StringIO()
    writer=csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue().encode()

def archive(name):return open_archive(folder/(name+'.tar.xz'))

def primary():return together(archive('behavior'),archive('final'))

def suites(root):
    return root,(archive('visits'),archive('visits-final')),(archive('permutations'),archive('permutations-final')),archive('paired')

def show(target):
    records=library(*suites(primary()))
    candidates=[(r,f) for r,f in records if target in (r['case'],r['group']+'/'+r['case'])]
    if len(candidates)!=1:raise SystemExit('Specify one group/case key from evidence/cases.csv')
    row,files=candidates[0]
    for name,path in files.items():
        print(name)
        for i,line in enumerate(path.read_text().splitlines(),1):print(f'{i:3d}  {line}')
    for k,v in row.items():print(k,v)
    print('For markers, _ means neither label and + means both. JSON null means unknown.')

if __name__=='__main__':show(sys.argv[1])
