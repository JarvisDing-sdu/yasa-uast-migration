"""Locate write targets and count visible binding metadata, independent of CLI exit status."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json, sys
from freeze import D
from wide import packed, parse

def visit(tree):
    stack = [tree]
    while stack:
        n = stack.pop()
        if isinstance(n,list):
            stack.extend(n)
        elif isinstance(n,dict):
            if n.get('type'):
                yield n
            stack.extend(v for k,v in n.items() if k not in ('_meta','loc') and isinstance(v,(dict,list)))

def collect(folder):
    entries = json.loads((folder/'manifest.json').read_bytes())['results']
    archive = json.loads(folder.with_suffix('.packed.json').read_bytes())
    rows, summary = [], Counter()
    for entry in entries:
        if entry['exitCode'] or entry['language']!='cpp':
            continue
        key = entry['entryId']
        assert entry['output']==key+'.json'
        data = packed(folder/(key+'.json.zst'))
        assert sha256(data).hexdigest()==archive[key]['sha256']
        root = parse(data)
        del data
        pending = Counter()
        for node in visit(root):
            info = node.get('_meta',{})
            if info.get('clangElementReference'):
                summary['boundReferences']+=1
            if node.get('type')=='MemberAccess' and info.get('clangDependent'):
                summary['visibleDependentMembers']+=1
            if info.get('clangDeferredAssignment'):
                left=node['elements'][0]
                dependent=info['clang'].get('type')=='<dependent type>'
                op=info['clangDeferredAssignment']['operator']
            elif node.get('type')=='AssignmentExpression' and node['left']['type']=='CallExpression':
                left=node['left']
                labels=left.get('_meta',{})
                if labels.get('clangIndexedReference') or labels.get('clangStoragePath'):
                    summary['boundCallWrites']+=1
                    continue
                dependent=bool(info.get('clangDependentAssignment'))
                op=node['operator']
            else:
                continue
            reason='dependent_assignment_target' if dependent else 'assignment_location_semantics'
            loc=info['originalLocation']
            callee=left.get('callee',{})
            name=callee.get('property',{}).get('name') or callee.get('name') or left['type']
            site=(str(Path(loc['physicalFile']).relative_to(D)),loc['start']['line'],op,name,reason)
            pending[site]+=1
        del root
        for reason in ('assignment_location_semantics','dependent_assignment_target'):
            assert sum(n for site,n in pending.items() if site[-1]==reason)==entry['conversionDiagnostics'].get(reason,0), (key,reason,pending)
        rows.extend(dict(entry=key,file=f,line=i,operator=o,name=n,reason=r,occurrences=c)
                    for (f,i,o,n,r),c in sorted(pending.items()))
    counts={}
    for reason in ('assignment_location_semantics','dependent_assignment_target'):
        sites=[r for r in rows if r['reason']==reason]
        counts[reason]=dict(units=len({r['entry'] for r in sites}),
            lines=len({(r['file'],r['line']) for r in sites}),
            occurrences=sum(r['occurrences'] for r in sites))
    return dict(counts=counts,metadata=dict(summary),targets=rows)

if __name__=='__main__':
    for tag in sys.argv[1:]:
        run,project=tag.split('/')
        folder=D/run/project
        assert folder.resolve()==folder and folder.parent.parent==D
        record=collect(folder)
        with folder.with_suffix('.targets.json').open('x') as output:
            json.dump(record,output,indent=2)
        print(tag,record['counts'],record['metadata'],flush=True)
