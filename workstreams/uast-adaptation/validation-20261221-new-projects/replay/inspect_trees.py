"""Read every batch artifact, then compare a separately exported tree for each TU."""
import argparse
from collections import Counter
from compression import zstd
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from scope import (ADAPTATION, FINAL, PLAN, digest, normalize, obj, require_space, save, sha,
                   sig, signature, snapshot, verify)
from export import command
from comparison import compare

sys.path.insert(0,str(ADAPTATION/'yasa-uast-adapter/scripts'))
from check_dump import check_tree, inspect as inspect_manifest


def tree_info(raw, entry, item, database):
    tree=json.loads(raw)
    key=entry['entryId']
    assert tree['type']=='CompileUnit' and isinstance(tree['body'],list)
    meta=tree['_meta']
    dump=meta['compilerDump']
    assert dump['compilationDatabase']==str(database)
    assert dump['backend']=='clang' and dump['systemHeaders']=='excluded_from_uast'
    assert dump['sourceFile']==entry['sourceFile']==item['file'] and dump['entryId']==key
    assert dump['argv']==item['arguments'] and dump['directory']==item['directory']
    assert dump['coverage']=='single_configuration' and dump['environment']=='current_process'
    assert dump['status']==entry['status'] and dump['frontend']==entry['frontend']
    assert meta['clangBackend']['unsupported']==entry['conversionDiagnostics']
    assert len(meta.get('parseErrors',[]))==entry['diagnostics']
    stderr=dump['compilerStderr']
    warnings=Counter(l.split('warning: ',1)[1] for l in stderr.splitlines() if 'warning: ' in l)
    result=dict(root=tree['type'], topLevel=len(tree['body']), rawSHA=sha(raw), bytes=len(raw),
                warnings=dict(warnings), stderrSHA=sha(stderr.encode()), frontend=dump['frontend'],
                unsupported=meta['clangBackend']['unsupported'], syntax=entry['diagnostics'])
    del tree,meta,dump
    result['normal']=normalize(raw,True)
    return result


def batch_file(work,name,row):
    path=work/'batch'/name/(row['entryId']+'.json.zst')
    assert row['output']==path.name.removesuffix('.zst')
    return zstd.decompress(path.read_bytes())


def validate(task):
    work,name,keyname,row,item,fingerprint=task
    raw=batch_file(work,keyname,row)
    assert len(raw)==fingerprint[0] and sha(raw)==fingerprint[1]
    prior=work/'validated'/keyname/(row['entryId']+'.json')
    if prior.exists():
        checked=obj(prior)
        assert checked['rawSHA']==fingerprint[1] and checked['bytes']==len(raw)
        assert checked['unsupported']==row['conversionDiagnostics'] and checked['frontend']==row['frontend']
        return checked
    with TemporaryDirectory(dir=work) as directory:
        tmp=Path(directory)
        (tmp/row['output']).write_bytes(raw)
        check_tree(tmp,row)
    answer=tree_info(raw,row,item,work/'receipts'/name/'target.json')
    return answer


def standalone(task):
    work,engine,name,keyname,version,entry,item=task
    directory=work/'individual'/keyname
    key=entry['entryId']
    file=directory/(key+'.json')
    if file.exists():
        stored=obj(file)
        assert stored['engine']==version and stored['entryId']==key
        return stored
    require_space(work)
    database=work/'receipts'/name/'target.json'
    with TemporaryDirectory(dir=work) as temp:
        out=Path(temp)/entry['output']
        cmd=command(database,item['file'],out,'--dumpAST')
        run=subprocess.run(cmd,cwd=engine,env=dict(os.environ,TMPDIR=str(work)),capture_output=True,timeout=600)
        info=dict(engine=version,entryId=key,command=cmd,exit=run.returncode,
                  stderr=run.stderr.decode(errors='replace')[-1000:])
        if not run.returncode:
            raw=out.read_bytes()
            single=json.loads(raw)['_meta']
            own=dict(entry, frontend=single['compilerDump']['frontend'],status=single['compilerDump']['status'],
                     diagnostics=len(single.get('parseErrors',[])),
                     conversionDiagnostics=single['clangBackend']['unsupported'])
            check_tree(Path(temp),own)
            info['tree']=tree_info(raw,own,item,database)
            prior=obj(work/'validated'/keyname/(key+'.json'))
            if prior['normal']!=info['tree']['normal']:
                (directory/(key+'.json.zst')).write_bytes(zstd.compress(raw,level=2))
        save(file,info)
    return info


def go(work,engine,name,mode,jobs,isolated=False):
    target=work/'receipts'/name
    scope,commands=verify(target)
    engine,version,keyname,records=compare(engine,work,name,isolated)
    receipt=obj(records/'export.json')
    assert receipt['scope']==digest(target/'scope.json') and receipt['engine']==version==sig(signature(engine))
    assert snapshot(Path(scope['root']),obj(target/'target.json'))==scope['files']
    manifest=obj(records/'manifest.json')
    assert manifest['language']=='c-cpp' and manifest['astBackend']=='clang'
    assert manifest['sourcePath']==scope['root'] and manifest['compilationDatabase']==str(target/'target.json')
    assert manifest['coverage']=='compilation_database_entries'
    assert manifest['total']==manifest['completed']==len(commands)==len(manifest['results'])
    rows=manifest['results']
    assert {row['entryId']:row['sourceFile'] for row in rows}=={k:v['file'] for k,v in commands.items()}
    folder=work/('validated' if mode=='check' else 'individual')/keyname
    folder.mkdir(parents=True,exist_ok=True)
    entries=[r for r in rows if r['exitCode']==0]
    assert {r['entryId'] for r in entries}==set(receipt['outputs'])
    if mode=='check':
        criteria=argparse.Namespace(expected=len(commands),manifest=records/'manifest.json',manifest_only=True)
        check=inspect_manifest(criteria)
        save(records/'check.json',check)
        print('manifest',name,check['statuses'],'issues',len(check['issues']),flush=True)
        fn=validate
        tasks=[(work,name,keyname,r,commands[r['entryId']],receipt['outputs'][r['entryId']]) for r in entries]
    else:
        fn=standalone
        tasks=[(work,engine,name,keyname,version,r,commands[r['entryId']]) for r in entries]
    results={}
    started=time.monotonic()
    # Use portable spawn workers so local verification does not need a socket server.
    with ProcessPoolExecutor(max_workers=jobs, mp_context=get_context('spawn')) as executor:
        for index,(row,proof) in enumerate(zip(entries,executor.map(fn,tasks),strict=True),1):
            key=row['entryId']
            if mode=='check':
                save(folder/(key+'.json'),proof)
            else:
                prior=obj(work/'validated'/keyname/(key+'.json'))
                proof['same']=proof.get('tree',{}).get('normal')==prior['normal']
            results[key]=proof
            if index%25==0 or index==len(entries):
                print(mode,name,index,len(entries),round(time.monotonic()-started,1),'s',flush=True)
    assert sig(signature(engine))==version and snapshot(Path(scope['root']),obj(target/'target.json'))==scope['files']
    save(records/(mode+'-trees.json'),results)
    if mode=='single':
        print(name,'matched',sum(row['same'] for row in results.values()),'of',len(commands),flush=True)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=['check','single'])
    parser.add_argument('work',type=Path)
    parser.add_argument('names',nargs='+',choices=PLAN)
    parser.add_argument('--engine',type=Path,default=Path('engine'))
    parser.add_argument('--isolated',action='store_true')
    parser.add_argument('--jobs',type=int,default=2,choices=range(1,7))
    a=parser.parse_args()
    for name in a.names:
        go(a.work.resolve(),a.engine.resolve(),name,a.mode,a.jobs,a.isolated)
