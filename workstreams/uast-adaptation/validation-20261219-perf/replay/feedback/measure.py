"""Rerun all four paired comparisons on an additional frozen mapper.

Reuse the trial verifier, input format, CLI and timing definitions verbatim.
The frozen first study never reads or writes the directories of this run.
"""
import json
from pathlib import Path
import re
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bench
from summarize import summarize


def configure(label):
    if not re.fullmatch('[a-z][a-z0-9_-]*',label) or label in ('base','candidate','formal'):
        raise ValueError('choose a separate snapshot')
    prefix = 'measure-' + label
    bench.out = bench.D / prefix
    bench.editions['candidate'] = (label+'-root/engine', 'native-v6', label)
    bench.basepath = lambda edition: bench.D/(prefix+'-'+edition)/'engine'
    old_reference = bench.reference
    bench.reference = lambda p, edition: old_reference(p, edition) if edition == 'base' else bench.D/label/p
    exclusive_write = bench.write

    def write(file, content):
        # A shared frozen input index can be reused only when every entry agrees.
        if file.parent == bench.D and file.name.startswith('bench-') and file.suffix == '.inputs' and file.exists():
            if json.loads(file.read_bytes()) != content:
                raise ValueError('compile database changed')
        else:
            exclusive_write(file, content)

    bench.write = write


if __name__ == '__main__':
    label, action = sys.argv[1:]
    configure(label)
    if action == 'prepare':
        bench.prepare()
    elif action == 'run':
        bench.run()
    elif action == 'summary':
        assert not list(bench.out.glob('*.failed.json'))
        result = summarize(lambda p:json.loads((bench.out/p).read_bytes()))
        (bench.out/'summary.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
        for edition in ('base','candidate'):
            print(edition, result['editions'][edition]['median_sums'])
        print(result['commands'],result['entries'],result['saved_pct'],result['pairs_won'])
    else:
        raise SystemExit('use measure.py LABEL prepare, then run, then summary')
