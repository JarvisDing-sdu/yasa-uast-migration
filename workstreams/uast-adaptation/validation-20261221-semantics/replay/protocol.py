"""Replay the semantic probes with the existing paired YASA driver."""
import argparse
import importlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PREVIOUS = ROOT.parent / 'validation-20261221-branches'
sys.path.insert(0, str(PREVIOUS / 'replay'))
import verify as previous
from freeze import digest, freeze, numeric, obj, room, save, sig, signature
from paths import assess
from receipts import check_invocation
from readback import sha
from bundle import Pack, open_archive
from run import run
# The existing driver imports several historical snapshots by filename.
# Put this round's generators and the branch replay utilities back on top.
sys.path[:0] = [str(HERE), str(PREVIOUS / 'replay')]
from pack import record

GROUPS = {k: importlib.import_module(k) for k in (
    'sequencing', 'gates', 'nested', 'pairs', 'lifetimes', 'ownership',
    'conversions', 'widths', 'transfer_check',
)}
MODES = previous.MODES
OLD = previous.FINAL
ARRAY_TRIAL = 'b0c3bca09db38f506daab758737510062e15c9f64b4344640378197cd4dc6a1d'
CHECKPOINT = '91506996931d04aad4a52a3f6448ca1bd41f323d2c729671ef3527cd15daa4cd'
FINAL = '7fd1e3446fecebb4a3e2659b69c7d7dea5daa7a0b93ecc3479dc14bb7ed9982c'
WITNESSES = dict(sequencing='local-and-0-c', lifetimes='forward-ref', ownership='guard-ptr',
                 widths='width-byte-0-cpp', gates='saved-0-cpp')
MID = {'combinations': '6a453056315135c21dc0ab0c6581e63db3ef11dc5d7837fd6ecedf7c87876d90',
       'lifetimes': '8edc502e621e52fd0c5fe3207656982325f5f32c2ab0d414280730edb1cd2a96',
       'nested': '4e3a295ca68be6008695e9e4ce9473fafb6285571756585b531b4d072c117558',
       'gates': ARRAY_TRIAL}


def execute(args):
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    for group in args.group or GROUPS:
        folder = work / group
        if not folder.exists():
            freeze(folder, args.glib.resolve(), args.recast.resolve(), args.jobs, GROUPS[group])
        plan = previous.native_programs(folder, GROUPS[group])
        for name, item in plan['cases'].items():
            if item['header'] == 'recast':
                assert digest(folder / name / 'Recast.h') == plan['headers']['recast'][1]
        for label, engine in [('before', args.before), ('final', args.engine)]:
            if not engine:
                continue
            dest = work / f'{label}-{group}'
            if dest.exists():
                raise FileExistsError(f'Choose a new destination for {dest}')
            run(folder, dest, engine.resolve(), MODES, args.jobs, True, None)
            for mode in MODES:
                scores = obj(dest / (mode + '.json'))
                assert set(scores) == set(plan['cases'])
                if label == 'final' and any(row['wrong'] for row in scores.values()):
                    raise ValueError(f'{group} {mode}: inspect result.json for the mismatched readings')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with Python assertions enabled')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('--group', action='append', choices=GROUPS)
    p.add_argument('--before', type=Path, help='optional pre-change Engine')
    p.add_argument('--engine', type=Path, default=Path('engine'))
    p.add_argument('--glib', type=Path, default=Path('/usr/include/glib-2.0'))
    p.add_argument('--recast', type=Path, default=Path('recastnavigation'))
    p.add_argument('--jobs', type=int, default=2, choices=range(1, 5))
    execute(p.parse_args())
