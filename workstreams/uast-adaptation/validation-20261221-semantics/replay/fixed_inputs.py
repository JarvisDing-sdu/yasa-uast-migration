"""Specialize each multi-input case without changing its body or observation lines."""
from protocol import GROUPS
from post import EXTRA
from conditions import Trial


def variants():
    modules = {**GROUPS, **{key: info[0] for key, info in EXTRA.items()}}
    for group, module in modules.items():
        for name, original in module.examples():
            if len(original.runs) <= 1:
                continue
            src, sites = original.build()
            marker = 'int main(int argc, char **argv) {\n    (void)argv;'
            assert src.count(marker) == 1 and src.count('argv') == 2 and not original.header
            for count, values in enumerate(original.runs, start=1):
                item = Trial(original.lang, f'int argc={count};\n'+original.body,
                             original.outputs, (values,), original.definitions)
                content, readings = item.build()
                assert content == src.replace(marker, 'int main(void) {\n    int argc='+str(count)+';')
                assert readings == [[n, [v]] for (n, _), v in zip(sites, values, strict=True)]
                yield group, name, count, item


def examples():
    for group, name, count, item in variants():
        yield f'{name}-arg{count}', item
