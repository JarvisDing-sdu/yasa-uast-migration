"""Validate the raw artifacts a second way, including equality of parsed UASTs."""
import json, hashlib, sys, re, pathlib, collections, filecmp
from pathlib import Path
from summary import read,digest,ROOT,HERE
sys.setrecursionlimit(8000)
pattern=re.compile(r'0x[0-9a-fA-F]+')
idkeys={'id','clangDeclarationId','declarationId','specializationDeclId'}
def parse(path):
    addresses={}
    def canon(pairs):
        row={}
        for k,v in pairs:
            if k in idkeys and type(v) is str and pattern.fullmatch(v):
                v=('ADDR',addresses.setdefault(v,len(addresses)))
            if k in row:raise ValueError('Duplicate JSON key')
            row[k]=v
        return row
    return json.loads(path.read_bytes(),object_pairs_hook=canon)
def locations(obj):
    return sorted([(u['unitId'],u['domainId'],u['sourceFile'],u['language'],u['status'],u['frontend']['actual'],u['diagnostics']) for u in obj['units']])
def read_cmd(name,i,side):
    m=read(ROOT/'raw'/name/f'{i:02}{side}'/'metrics.json')
    assert m['exit']==2 and m['manifest_status']=='partial' and not m['timed_out']
    assert m['sample_errors']==0 and m['samples']>0
    return m['command']
def main():
    results={}
    for name,count in [('abseil',14),('jsoncpp',3)]:
        root=ROOT/'raw'/name
        ref=root/'01A'/'report'
        golden=read(ref/'analysis-manifest.json')
        runs=list(range(1,11)) + (list(range(12,22)) if name=='jsoncpp' else [])
        command=read_cmd(name,1,'A')
        actual=[]
        for i in runs:
            paths=[root/f'{i:02}{s}'/'report' for s in 'AB']
            for v,p in zip('AB',paths):
                assert read_cmd(name,i,v)==command
                assert filecmp.cmp(ref/'callgraph.json',p/'callgraph.json',shallow=False)
                manifest=read(p/'analysis-manifest.json')
                assert manifest['inputs']==golden['inputs'] and locations(manifest)==locations(golden)
                assert manifest['diagnostics']==golden['diagnostics'] and manifest['status']==golden['status']=='partial'
                assert len(manifest['units'])==count
                assert len(list((p/'units').glob('*/uast.json')))==count
                assert all(u['frontend']['actual']=='native' and u['status']=='partial' for u in manifest['units'])
                assert not any(d.get('status')!='partial' for d in manifest['domains'])
            for a in (paths[0]/'units').glob('*/uast.json'):
                b=paths[1]/a.relative_to(paths[0])
                assert parse(a)==parse(b),(a,b)
            actual.append(i)
            print(name,i,'matched',flush=True)
        results[name]={'measured_pairs':actual,'same_argv':True,'same_graph_raw':True,'same_manifest_input_and_unit_diagnostics':True,'uast_pairs_parse_and_compare':count*len(actual)}
    (HERE/'independent.json').write_text(json.dumps(results,indent=2)+'\n')
if __name__=='__main__': main()
