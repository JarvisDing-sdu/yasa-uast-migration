"""Bind a YASA run to the exact CMake target before inspecting any exported tree."""
import argparse
from collections import Counter
import json
from pathlib import Path
import shlex
import sys

from build import HERE, PROJECTS, digest, require_space, save

ADAPTATION = HERE.parent.parent
sys.path.insert(0,str(ADAPTATION/'validation-20261221-semantics/replay'))
from protocol import FINAL, obj, sig, signature
from project import identifiers, normalize, sha
sys.path.insert(0,str(HERE))
PLAN = obj(HERE/'plan.json')


def select(record, database):
    # Use CMake's object target, not an include path, a source substring or the manifest.
    part = 'CMakeFiles/' + record['target'] + '.dir'
    return [entry for entry in database if ('/'+part+'/') in entry['output']]


def by_id(entries):
    commands = {}
    for item in entries:
        args = item.get('arguments') or shlex.split(item['command'])
        key = identifiers(dict(item,arguments=args))
        assert key not in commands
        commands[key] = dict(directory=item['directory'],file=item['file'],arguments=args)
    return commands


def snapshot(folder, inputs):
    files = {Path(row['file']) for row in inputs}
    for base in (folder/'src', folder/'out'):
        for path in base.rglob('*'):
            if path.suffix.lower() in ('.h','.hpp','.hxx','.hh','.inl','.inc','.ipp','.tpp','.def','.inl','.txx','.tcc','.h++') and path.is_file():
                files.add(path)
    return {str(f.relative_to(folder)): digest(f) for f in sorted(files)}


def prepare(work, engine, name):
    folder=work/'srcset'/name
    db=folder/'out/compile_commands.json'
    metadata=obj(folder/'build.json')
    assert metadata['recipe']==PROJECTS[name]
    assert [s['exit'] for s in metadata['phases']]==[0,0]
    assert all(digest(folder/(p['stage']+'.log'))==p['log'] for p in metadata['phases'])
    assert digest(work/(name+'.tar.gz'))==metadata['recipe']['sha256']
    target=work/'receipts'/name
    target.mkdir(parents=True,exist_ok=False)
    selection=select(PROJECTS[name],obj(db))
    assert len(selection)==PLAN[name]['units']
    assert all(Path(r['output']).is_file() and Path(r['file']).is_file() for r in selection)
    commands=by_id(selection)
    sources={str(Path(t['file']).relative_to(folder)) for t in selection}
    assert len(sources)==len(selection) and PLAN[name]['main'] in sources
    files=snapshot(folder,selection)
    assert PLAN[name]['origin'] in files
    size={p:len((folder/p).read_bytes().splitlines()) for p in sorted(sources)}
    stamp=sig(signature(engine))
    assert stamp==FINAL
    (target/'cmake.json').write_bytes(db.read_bytes())
    save(target/'target.json',selection)
    for path in ('configure.log','build.log','build.json'):
        (target/path).write_bytes((folder/path).read_bytes())
    save(target/'scope.json',dict(name=name, root=str(folder), build=digest(folder/'build.json'),
         database=digest(db), selected=digest(target/'target.json'), plan=PLAN[name], engine=stamp,
         files=files, lines=size, ids=sorted(commands), language=dict(Counter('c' if f.endswith('.c') else 'cpp' for f in sources))))
    print(name,len(sources),'target entries,',len(obj(db)),'database entries,',sum(size.values()),'main-file lines,',digest(target/'scope.json'),flush=True)


def verify(target):
    scope=obj(target/'scope.json')
    name=scope['name']
    assert scope['engine']==FINAL and scope['plan']==PLAN[name]
    assert digest(target/'cmake.json')==scope['database']
    assert digest(target/'build.json')==scope['build']
    assert digest(target/'target.json')==scope['selected']
    meta=obj(target/'build.json')
    assert meta['recipe']==PROJECTS[name] and [p['exit'] for p in meta['phases']]==[0,0]
    assert all(digest(target/(p['stage']+'.log'))==p['log'] for p in meta['phases'])
    db=select(PROJECTS[name],obj(target/'cmake.json'))
    assert db==obj(target/'target.json')
    commands=by_id(db)
    assert len(commands)==PLAN[name]['units'] and sorted(commands)==scope['ids']
    names={str(Path(v['file']).relative_to(scope['root'])) for v in commands.values()}
    assert names==set(scope['lines']) and names<=set(scope['files'])
    return scope,commands


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work',type=Path)
    parser.add_argument('--engine',type=Path,default=Path('engine'))
    args=parser.parse_args()
    for name in PLAN:
        prepare(args.work.resolve(),args.engine.resolve(),name)
        verify(args.work.resolve()/'receipts'/name)
