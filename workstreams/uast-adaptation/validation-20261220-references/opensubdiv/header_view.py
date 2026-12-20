"""Turn the audited readbacks into one self-contained, offline exhibit."""
import json
from experiment import here, drivers
from permutation import drivers as controls, plans


def render(summary):
    study = summary['headers']
    results = {}
    controls_data = summary['permutations']
    for control, cases in [(False, drivers()), (True, controls())]:
        for key, src, plan in cases:
            lines = src.splitlines()
            if control:
                current = controls_data['cases'][key]
                addresses = controls_data['positions']
                versions = {'r9': dict(values=current['values'], calls=current['calls'],
                                       diagnostics={m:sum(x.values()) for m,x in current['gaps'].items()})}
            else:
                addresses = [k for k, _ in study['expected']]
                versions = {}
                for tag, snapshot in study['snapshots'].items():
                    case = snapshot['cases'][key]
                    versions[tag] = dict(values=case['actual'], calls=case['direct_targets'],
                                         diagnostics={m:sum(x.values()) for m,x in case['conversion'].items()})
            rows = []
            for i, (var, (line, value)) in enumerate(zip(addresses, plan['expected'], strict=True)):
                assert lines[line-1].strip() == f'observe_integer({var},__LINE__);'
                changed = value != 13 if control else i < 7
                rows.append(dict(line=line, var=var, expected=value, changed=changed,
                                 **{k:v['values'][i] for k,v in versions.items()}))
            assert len(rows) == 10
            assert control == (key in plans)
            results[key] = dict(rows=rows, versions=versions, lines=lines)
    payload = json.dumps(results, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    template = (here/'readings.template.html').read_text()
    assert template.count('@@STUDY@@') == 1 and len(results) == 10
    return template.replace('@@STUDY@@', payload).encode()
