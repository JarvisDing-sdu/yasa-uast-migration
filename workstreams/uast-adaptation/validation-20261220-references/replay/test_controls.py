"""Negative controls for reading archived observations. All edits are memory-only."""
import json
from catalog import evidence, final
from audit_trials import check_row, require_final
from bundle import open_archive
from recheck import obj


def run(export):
    checked = []
    for group, name in (('aliases', 'names-read-cpp'), ('dev', 'index-plus-c')):
        item = obj(export / group / 'plan.json')['cases'][name]
        for mode in ('auto', 'off'):
            batch = final(group, mode)
            folder = export / batch / name
            path = folder / 'measure.jsonl'
            raw = path.read_bytes()

            def validate(data):
                result = check_row(data, batch, group, name, item, mode)
                require_final(result, item)

            # Positive control: the very same path and metadata must pass first.
            validate(export)

            def reject(label, replacements):
                other = type(export)(data={**export.bank, **{str(k): v for k, v in replacements.items()}})
                try:
                    validate(other)
                except (AssertionError, ValueError, KeyError):
                    checked.append((group, mode, label))
                else:
                    raise AssertionError((name, mode, 'accepted invalid record', label))

            events = [json.loads(row) for row in raw.splitlines()]
            for label, changed in [('missing', events[1:]), ('duplicate', [events[0], *events]),
                                   ('out-of-order', [events[1], events[0], *events[2:]])]:
                reject(label, {path: serialize(changed)})

            # Update both the raw measurement and its cached grade. A consistent
            # but wrong observation still has to fail against the independent plan.
            changes = [(0, None)]
            if group == 'aliases':
                changes.extend([(0, [14, 16, 37]), (1, [14])])
            else:
                changes.append((2, 30))
            for index, replacement in changes:
                changed = [json.loads(row) for row in raw.splitlines()]
                if group == 'aliases':
                    changed[index]['values'] = replacement
                else:
                    changed[index]['first']['value'] = replacement
                score = obj(folder / 'result.json')
                score['actual'][index][1] = replacement
                score['wrong'] = [changed[index]['line']]
                score['unresolved'] = int(replacement is None)
                reject('reading ' + str(replacement), {
                    path: serialize(changed), folder / 'result.json': json.dumps(score).encode()
                })

            misplaced = [json.loads(row) for row in raw.splitlines()]
            misplaced[0]['file'] += '.other'
            reject('other file', {path: serialize(misplaced)})
            modified = obj(folder / 'report/analysis-manifest.json')
            modified['units'][0]['frontend']['actual'] = 'cli' if mode == 'auto' else 'native'
            reject('other frontend', {folder / 'report/analysis-manifest.json': json.dumps(modified).encode()})
            assert raw == path.read_bytes()
    assert len(checked) == len(set(checked)) == 30
    return len(checked)


def serialize(events):
    return ''.join(json.dumps(event) + '\n' for event in events).encode()


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable Python assertions')
    print('rejected', run(open_archive(evidence / 'final.tar.xz')), 'perturbed records')
