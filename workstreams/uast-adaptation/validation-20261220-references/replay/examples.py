"""Create a network-free source and observation browser from verified trials."""
import json
from catalog import base, final, first, here, multi


def viewcases(dev, plans, runs):
    # Each row is one observation site, independent of compiler runs or modes.
    for group, items in plans.items():
        for name, item in items.items():
            src = dev / group / name / ('main.' + item['lang'])
            original, initial, native, cli = [
                runs[run][name]
                for run in (base[group], first[group], final(group, 'auto'), final(group, 'off'))
            ]
            assert native['actual'] == cli['actual']
            lines = src.read_text().splitlines()
            sites = []
            for i, (line, expected) in enumerate(item['expected']):
                values = [trial['actual'][i] for trial in (original, initial, native)]
                assert all(n == line for n, value in values)
                sites.append(dict(line=line, expected=expected,
                                  before=values[0][1], first=values[1][1], after=values[2][1],
                                  runs=[r[i] for r in item.get('runs', [])]))
            yield dict(id=f'{group}/{name}', group=group, name=name, lang=item['lang'],
                       phase='two-input' if group in multi else
                       ('fixed-transfer' if group == 'reserve' else 'fixed-development'),
                       lines=lines, sites=sites, wrong=len(original['wrong']),
                       status=original['status'], firstRun=first[group],
                       mid=first[group] != base[group] and group != 'reserve')


def render(dev, plans, runs, metrics):
    cases = list(viewcases(dev, plans, runs))
    assert len({c['id'] for c in cases}) == metrics['all']['both']['after']['programs']
    assert sum(len(c['sites']) for c in cases) == metrics['all']['both']['after']['sites']
    totals = {k: group['both'] for k, group in metrics.items()}
    payload = json.dumps(dict(cases=cases, totals=totals), ensure_ascii=False,
                         separators=(',', ':'), allow_nan=False).replace('<', r'\u003c')
    template = (here / 'examples.template.html').read_text()
    assert template.count('__DATA__') == 1
    return template.replace('__DATA__', payload).encode()
