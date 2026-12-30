"""Post-observation, non-scoring controlled comparisons of C++ lvalue expressions."""

from pathlib import Path
import argparse
from cpp_contexts import run_check
from family import catalog


def specs():
    choices = {
        "reference": ("int &slot = k ? a : b;", "slot"),
        "conditional": ("", "(k ? a : b)"),
        "comma": ("int &slot = k ? a : b;", "(static_cast<void>(k), slot)"),
        "indirect": ("int *slot = k ? &a : &b;", "*slot"),
        "return_reference": (
            "auto choose = [&]() -> int& { return k ? a : b; };",
            "choose()",
        ),
        "return_pointer": ("auto choose = [&]() { return k ? &a : &b; };", "*choose()"),
    }
    for kind, (prefix, target) in choices.items():
        for op, expr in (("simple", "= x"), ("compound", "+= x")):
            name = kind + "_" + op
            code = f"""int observe(int x,int k){{
    int a = 3, b = 7;
    {prefix}
    {target} {expr};
    return a + 10 * b;
}}
"""
            grid = []
            for x, k in catalog.DOMAIN:
                a, b = 3, 7
                if k:
                    a = x if op == "simple" else a + x
                else:
                    b = x if op == "simple" else b + x
                grid.append(a + 10 * b)
            yield name, dict(group=op, header="", mode=None, code=code, expected=grid)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--jobs", type=int, default=3)
    a = p.parse_args()
    run_check(a.out, a.jobs, dict(specs()))
