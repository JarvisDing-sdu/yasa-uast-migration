"""Countercheck a Jolt source range with a fresh and a reused precompiled header."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess

from benchmark import AFTER, obj, save, sig, signature, scope, require_space, zstd, digest
from evidence import Pack, open_archive
from export import command
from inspect_trees import tree_info
from identity_check import MANGLED

# An additional experiment, selected after seeing the strict comparisons.
FILES = ('src/Jolt/Core/Factory.cpp','src/Jolt/Physics/Collision/PhysicsMaterial.cpp')
LINE = 452
HEADER = 'src/Jolt/Core/Core.h'
TRIALS = {'alone':[1], 'pair':[0,1], 'repeat':[1]}


def measure(work, result):
    if result.exists():
        raise FileExistsError(result)
    candidate = work/'candidate'
    folder = work/'receipts/jolt'
    meta, commands = scope.verify(folder)
    root = Path(meta['root'])
    files = obj(folder/'target.json')
    assert scope.snapshot(root,files)==meta['files']
    assert sig(signature(candidate))==meta['engine']==AFTER
    selected = [next(f for f in files if f['file']==str(root/rel)) for rel in FILES]
    scratch = work/'cache-control'
    scratch.mkdir()
    db = scratch/'commands.json'
    bag = Pack()
    # Each run uses the very same path so a path change cannot explain a difference.
    for stage, indices in TRIALS.items():
        require_space(work)
        inputs = [selected[i] for i in indices]
        save(db, inputs)
        out = scratch/stage
        args = command(db,root,out,'--dumpAllAST',1)
        proc = subprocess.run(args,cwd=candidate,timeout=180,capture_output=True)
        assert proc.returncode==0, (args,proc.stderr[-500:])
        assert obj(db)==inputs
        manifest = obj(out/'manifest.json')
        request = dict(engine=AFTER,command=args,exit=proc.returncode,database=digest(db))
        # Pack reads its paths at save time. Freeze this trial before reusing the database.
        save(out/'request.json',request)
        (out/'commands.json').write_bytes(db.read_bytes())
        bag.add(stage+'/request.json',out/'request.json')
        bag.add(stage+'/commands.json',out/'commands.json')
        bag.add(stage+'/manifest.json',out/'manifest.json')
        for row in manifest['results']:
            key = row['entryId']
            raw = (out/row['output']).read_bytes()
            info = tree_info(raw,row,commands[key],db)
            print(stage,Path(row['sourceFile']).name,row['timings'].get('expandedPchUnits',0),info['normal']['hash'],flush=True)
            path = out/(key+'.json.zst')
            path.write_bytes(zstd.compress(raw,level=5))
            assert zstd.decompress(path.read_bytes())==raw
            bag.add(stage+'/'+path.name,path)
    assert scope.snapshot(root,files)==meta['files'] and sig(signature(candidate))==AFTER
    bag.add('Core.h',root/HEADER)
    bag.save(result)


def alias_span(raw, source):
    pending = [json.loads(raw)]
    found = []
    while pending:
        node = pending.pop()
        if isinstance(node,list):
            pending.extend(node)
        if not isinstance(node,dict):
            continue
        meta = node.get('_meta') or {}
        loc = meta.get('originalLocation') or {}
        if ((meta.get('clang') or {}).get('kind')=='TypeAliasDecl' and
            (meta.get('typedef') or {}).get('name')=='uint' and
            loc.get('physicalFile')==str(source) and loc['start']['line']==LINE):
            found.append(node['loc'])
        pending.extend(node.values())
    alias, = found
    return dict(start=alias['start'],end=alias['end'])


def verify(result, base):
    bank = open_archive(result)
    meta, commands = scope.verify(base)
    root = Path(meta['root'])
    assert digest(bank/'Core.h')==meta['files'][HEADER]
    assert (bank/'Core.h').read_text().splitlines()[LINE-1].strip()=='using uint = unsigned int;'
    files = obj(base/'target.json')
    selected = [next(item for item in files if item['file']==str(root/f)) for f in FILES]
    data = {}
    symbols, stats = [], []
    paths = set()
    for stage,indices in TRIALS.items():
        request = obj(bank/stage/'request.json')
        manifest = obj(bank/stage/'manifest.json')
        db = Path(manifest['compilationDatabase'])
        paths.add(db)
        assert obj(bank/stage/'commands.json')==[selected[i] for i in indices]
        assert request==dict(engine=AFTER,command=command(db,root,db.parent/stage,'--dumpAllAST',1),
                             exit=0,database=digest(bank/stage/'commands.json'))
        rows = manifest['results']
        assert manifest['total']==manifest['completed']==len(rows)==len(indices)
        assert {r['sourceFile'] for r in rows}=={str(root/FILES[i]) for i in indices}
        for row in rows:
            key = row['entryId']
            raw = zstd.decompress((bank/stage/(key+'.json.zst')).read_bytes())
            tree = tree_info(raw,row,commands[key],db)
            assert not tree['syntax'] and tree['frontend']['actual']=='native'
            if row['sourceFile']==str(root/FILES[1]):
                symbols.append(MANGLED.findall(raw))
                stats.append(tree['unsupported'])
                data[stage] = dict(usedPch=bool(row['timings'].get('expandedPchUnits')),
                                   digest=tree['normal']['hash'],span=alias_span(raw,root/HEADER))
    assert len(paths)==1 and set(data)==set(TRIALS)
    return dict(source=FILES[1],companion=FILES[0],header=HEADER,aliasLine=LINE,trials=data,
                sameDiagnostics=all(one==stats[0] for one in stats),
                sameOrder=all(names==symbols[0] for names in symbols),
                sameSymbols=all(Counter(names)==Counter(symbols[0]) for names in symbols))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('result',type=Path)
    a=p.parse_args()
    measure(a.work.resolve(),a.result)
    print(verify(a.result,a.work/'receipts/jolt'))
