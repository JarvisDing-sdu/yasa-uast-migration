"""Independent frontend cross-check for primary-source C functions."""
import json, shlex, os, subprocess, sys, hashlib
from collections import Counter
from pathlib import Path
from compression import zstd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from check_projects import D,ROOT,kind,name,pos,entry_id,verify_input
from look import walk

ATOMICS='--atomics' in sys.argv
EVALUATED='--operations' in sys.argv or ATOMICS
RAW=D/('atomics' if ATOMICS else 'events')
OUT=D/'event-operations' if EVALUATED and not ATOMICS else RAW
if not __debug__:raise RuntimeError('assertions disabled')
def sha(b):return hashlib.sha256(b).hexdigest()
def reference(row, plugin=None):
    args=row.get('arguments') or shlex.split(row['command'])
    args=list(args)
    if '-o' in args:
        i=args.index('-o')
        del args[i:i+2]
    args.remove('-c')
    assert Path(args[0]).samefile(os.environ['CC'])
    args+=['-fsyntax-only','-Xclang','-load','-Xclang',str(plugin or D/('clang-atomics.so' if ATOMICS else 'clang-events.so')),
           '-Xclang','-add-plugin','-Xclang','source-events']
    proc=subprocess.run(args,cwd=row['directory'],capture_output=True,check=True)
    lines=proc.stdout.decode().splitlines()
    assert lines and lines[0]=='EVENTS1'
    records={}
    for line in lines[1:]:
        typ,at,arg=line.split('\t')
        if typ=='function':
            assert arg not in records
            events=records[arg]=[]
        else:events.append([typ,int(at),arg])
    return dict(records=records,stderr=proc.stderr.decode(),file=Path(row['file']).relative_to(D).as_posix(),
                source=sha(Path(row['file']).read_bytes()),digest=sha(proc.stdout))

def operations(node,excluded):
    if isinstance(node,list):
        for child in node:yield from operations(child,excluded)
    if not isinstance(node,dict):return
    if 'type' in node:
        ck=node.get('_meta',{}).get('clang',{}).get('kind')
        if node['type']=='CallExpression' and ck in ('VAArgExpr','OffsetOfExpr','UnaryExprOrTypeTraitExpr'):
            callee=name(node['callee'])
            excluded[ck+' '+str(callee)+'/'+str(len(node['arguments']))]+=1
            if ck=='UnaryExprOrTypeTraitExpr' and not node['_meta'].get('clangVlaSize'):
                for sub in walk(node['arguments']):
                    if sub['type']=='CallExpression':
                        excluded['unevaluated '+str(name(sub['callee']))+'/'+str(len(sub['arguments']))]+=1
                return
        elif not (node['type']=='LabeledStatement' and ck in ('CaseStmt','DefaultStmt') and
                  not node['_meta'].get('clangNestedSwitchLabel')):
            yield node
    for key,child in node.items():
        if key not in ('parent','_meta','loc'):yield from operations(child,excluded)

def check_tree(t,source,excluded):
    result={}
    for f in kind(t,'FunctionDefinition'):
        if not f.get('body') or pos(f)[0]!=source:continue
        fn=name(f['id'])
        assert fn and fn not in result
        events=result[fn]=[]
        for n in operations(f['body'],excluded) if EVALUATED else walk(f['body']):
            ty=n['type']
            meta=n.get('_meta',{})
            ck=meta.get('clang',{}).get('kind')
            arg=''
            if ty=='CallExpression':
                callee=n['callee']
                target=name(callee) if callee['type']=='Identifier' or (callee['type']=='MemberAccess' and not callee['computed']) else '@'
                event='AtomicExpr' if ATOMICS and ck=='AtomicExpr' else 'CallExpr'
                if event=='AtomicExpr':
                    assert meta['clangAtomic']['argumentOrder']=='source' and meta['clangAtomic']['builtin']==target
                arg=f"{target}/{len(n['arguments'])}"
            elif ty=='AssignmentExpression':
                event='assign'
                arg=n['operator']
            elif ty=='UnaryExpression' and n['operator'] in ('++','--'):
                event='change'
                arg=n['operator']
            elif ty=='Noop' and ck=='GotoStmt':
                event=ck
                arg=meta['goto']
            elif ty=='LabeledStatement' and ck=='LabelStmt':
                event=ck
                arg=name(n['label'])
            elif ty in ('CaseClause','LabeledStatement') and ck in ('CaseStmt','DefaultStmt'):
                if meta.get('clangSwitchPrefix'):continue
                event=ck
            elif ty=='ConditionalExpression':event='ConditionalOperator'
            elif ty=='WhileStatement' and ck=='DoStmt':event='DoStmt'
            elif ty in ('IfStatement','WhileStatement','ForStatement','ReturnStatement',
                         'SwitchStatement','BreakStatement','ContinueStatement'):
                event=ty.replace('Statement','Stmt')
            else:continue
            events.append([event,pos(n)[1],arg])
    return result

def compare(p,label,reference,selected):
    units={}
    d=D/label/p
    cmd={r['entryId']:r for r in json.loads((d/'manifest.json').read_bytes())['results']}
    for key,(row,db) in selected.items():
        assert Path(row['file']).is_file() and sha(Path(row['file']).read_bytes())==reference[key]['source']
        assert cmd[key]['sourceFile']==row['file'] and cmd[key]['language']=='c'
        raw=d/cmd[key]['output']
        data=raw.read_bytes() if raw.exists() else zstd.decompress(raw.with_suffix('.json.zst').read_bytes())
        doc=json.loads(data)
        verify_input(doc,cmd[key],row,db)
        excluded=Counter()
        got=check_tree(doc,row['file'],excluded)
        want=reference[key]['records']
        examples=[]
        total=Counter()
        found=Counter()
        common=Counter()
        for fn in sorted(set(want)|set(got)):
            left=Counter(map(tuple,want.get(fn,[])))
            right=Counter(map(tuple,got.get(fn,[])))
            total.update(e[0] for e in left.elements())
            found.update(e[0] for e in right.elements())
            common.update(e[0] for e in (left & right).elements())
            if left!=right or fn not in want or fn not in got:
                examples.append(dict(fn=fn,lost=fn not in got,extra=fn not in want,
                                     missing=sorted((left-right).elements()),added=sorted((right-left).elements())))
        units[key]=dict(reference=total,actual=found,common=common,functions=len(want),exported=len(got),
                        primary=reference[key]['file'],diff=examples,raw=sha(data))
        if EVALUATED:units[key]['excluded']=excluded
        del doc,data
    return units

def run(mode,p):
    OUT.mkdir(exist_ok=True)
    db=D/(p+'-build')/'compile_commands.json'
    selected={entry_id(r):(r,db) for r in json.loads(db.read_bytes()) if r['file'].endswith('.c')}
    assert selected
    f=RAW/('reference-'+p+'.json')
    if mode=='reference':
        assert not f.exists()
        expected={k:reference(r) for k,(r,_) in selected.items()}
        f.write_text(json.dumps(expected,separators=(',',':'))+'\n')
        print(p,len(selected),sum(len(t['records']) for t in expected.values()),'functions',flush=True)
    else:
        expected=json.loads(f.read_bytes())
        assert set(expected)==set(selected)
        data=compare(p,mode,expected,selected)
        results=OUT/(mode+'-'+p+'.json')
        assert not results.exists()
        results.write_text(json.dumps(data,separators=(',',':'))+'\n')
        print(mode,p,len(data),'functions',sum(r['functions'] for r in data.values()),'different',sum(len(r['diff']) for r in data.values()),
              'missing',sum(len(d['missing']) for r in data.values() for d in r['diff']),
              'unexpected',sum(len(d['added']) for r in data.values() for d in r['diff']),flush=True)
if __name__=='__main__':
    if ATOMICS:sys.argv.remove('--atomics')
    elif EVALUATED:sys.argv.remove('--operations')
    for p in sys.argv[2:]:run(sys.argv[1],p)
