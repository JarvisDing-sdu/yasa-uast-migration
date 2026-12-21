"""Examine strict dump mode differences without weakening the equality test."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path
import json

from benchmark import PLAN, AFTER, obj, save, scope, sig, read_headers, zstd
from identity_check import compare, supplement
from inspect_trees import batch_file


def review(task):
    work, project, key, row = task
    box = work/'receipts'/project
    meta = obj(box/'scope.json')
    root = Path(meta['root'])
    headers = set(meta['files']) - set(meta['lines'])
    delta = compare(task)
    delta['supplement'] = supplement(task)
    def definitions(raw, expected):
        assert scope.sha(raw) == expected
        return sig(read_headers.actual(json.loads(raw), root, headers))
    single = work/'individual'/project/(key+'.json.zst')
    delta['batchHeaders'] = definitions(batch_file(work,project,row),delta['batch'])
    delta['singleHeaders'] = definitions(zstd.decompress(single.read_bytes()),delta['single'])
    return delta


def examine(work, name, jobs):
    folder = work/'receipts'/name
    scope.verify(folder)
    batch = obj(folder/'check-trees.json')
    single = obj(folder/'single-trees.json')
    rows = {r['entryId']:r for r in obj(folder/'manifest.json')['results']}
    assert set(rows) == set(batch) == set(single)
    for key, result in single.items():
        assert result['engine']==AFTER and result['entryId']==key and not result['exit']
        assert result['same']==(result['tree']['normal']==batch[key]['normal'])
    (work/'identities'/name).mkdir(exist_ok=True,parents=True)
    tasks = [(work,name,k,r) for k,r in rows.items() if not single[k]['same']]
    results = {}
    with ProcessPoolExecutor(jobs,mp_context=get_context('spawn')) as pool:
        for pos, (task, result) in enumerate(zip(tasks,pool.map(review,tasks),strict=True),1):
            results[task[2]] = result
            if pos%20==0:
                print(name,pos,len(tasks),flush=True)
    save(folder/'identities.json', results)
    print(name,Counter(x['classification'] for x in results.values()),
          'header changes',sum(x['singleHeaders']!=x['batchHeaders'] for x in results.values()),flush=True)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work',type=Path)
    parser.add_argument('names',nargs='+',choices=PLAN)
    parser.add_argument('--jobs',type=int,default=2,choices=range(1,5))
    args = parser.parse_args()
    for name in args.names:
        examine(args.work.resolve(),name,args.jobs)
