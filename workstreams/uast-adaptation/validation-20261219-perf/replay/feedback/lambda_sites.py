"""Supplement raw symbol differences, never replace the original strict result."""
from collections import defaultdict
import json, re, sys
from pathlib import Path
from events import D, zstd, pos, sha, kind, name

if not __debug__: raise RuntimeError('enable assertions')
anon=re.compile(r'\$_[0-9]+')
closure=re.compile(r'\(lambda at (.+?):(\d+):(\d+)\)')
def clang(t):
    return t.get('_meta',{}).get('clang',{})

def body_calls(n):
    if isinstance(n,list):
        for v in n:yield from body_calls(v)
    if not isinstance(n,dict):return
    if n.get('type') in ('FunctionDefinition','LambdaExpression','FunctionExpression'):
        yield from body_calls(n.get('_meta',{}).get('clangCaptureInitializers'))
        return
    if n.get('type')=='CallExpression':yield n
    for k,v in n.items():
        if k not in ('_meta','loc','parent'):yield from body_calls(v)

def examine(phase,p):
    result={}
    ref=json.loads((D/'selected'/('reference-'+p+'.json')).read_bytes())
    findings=json.loads((D/'selected'/(phase+'-'+p+'.json')).read_bytes())
    assert set(findings)==set(ref)
    for k,row in findings.items():
        if not row['errors']:continue
        f=D/phase/p/(k+'.json')
        raw=f.read_bytes() if f.exists() else zstd.decompress(f.with_suffix('.json.zst').read_bytes())
        assert sha(raw)==row['raw'] and ref[k]['digest']==row['reference']
        tree=json.loads(raw)
        fns=defaultdict(list)
        for n in kind(tree,'FunctionDefinition'):
            if n.get('body') and clang(n).get('mangledName'):
                fns[clang(n)['mangledName']].append(n)
        entries=[]
        for caller,errors in row['errors'].items():
            body,=fns[caller]
            # Preserve the correspondence of occurrences across this caller,
            # e.g. two different closures cannot map to the same ordinal.
            renames={}
            for category,(tag,line,func,argc),want,got in errors:
                assert category=='symbol' and want!=got
                assert anon.sub('$_',want)==anon.sub('$_',got)
                left,=anon.findall(want)
                right,=anon.findall(got)
                assert renames.setdefault(left,right)==right
                reference,=[r for r in ref[k]['functions'][caller][2] if
                    r[:4]==[tag,line,func,want] and len(r[4])==argc]
                target,=fns[got]
                assert pos(target['id'])==tuple(reference[6:8])
                assert name(target['id'])==func
                use,=[c for c in body_calls(body['body']) if clang(c).get('kind')==tag and
                      pos(c)==(str(D/row['file']),line) and name(c['callee'])==func and len(c['arguments'])==argc]
                callee=use['callee']
                link=(callee.get('property') or callee).get('_meta',{}).get('clangDeclarationId')
                direct=use.get('_meta',{}).get('clangSameUnitMethod') or callee.get('_meta',{}).get('clangDirectMethod')
                assert (link and link==clang(target)['id']) or direct==got
                lambdas=[n for n in use['arguments'] if closure.search(clang(n).get('type',''))]
                arg,=lambdas
                a,=set(closure.findall(clang(arg)['type']))
                assert pos(arg)==(a[0],int(a[1]))==pos(use)
                assert set(closure.findall(clang(target)['type']))=={a}
                entries.append(dict(caller=caller,call=line,callee=func,raw=[want,got],
                    declaration=[Path(reference[6]).relative_to(D).as_posix(),reference[7]],
                    closure=[row['file'],int(a[1]),int(a[2])],argument=use['arguments'].index(arg),
                    sameId=bool(link and link==clang(target)['id']),sameSymbol=bool(direct and direct==got)))
            assert len(renames)==len(set(renames.values()))
        result[k]=dict(file=row['file'],reference=row['reference'],raw=row['raw'],entries=entries)
    print(phase,p,len(result),sum(len(r['entries']) for r in result.values()),flush=True)
    with (D/'review'/f'{phase}-lambdas-{p}.json').open('x') as f:
        json.dump(result,f,separators=(',',':'))

if __name__=='__main__':examine(*sys.argv[1:])
