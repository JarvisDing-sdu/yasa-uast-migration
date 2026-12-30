"""Compile the original fixtures. The C driver never receives the expected labels."""

import subprocess
import tempfile
from pathlib import Path

from catalog import CASES, DOMAIN, SUPPORT_UNITS, expected

FLAGS = ["-std=c11", "-pedantic", "-Wall", "-Wextra", "-Werror"]
MATRIX = (("clang", "0"), ("clang", "2"), ("gcc", "0"), ("gcc", "2"))


def classify(values):
    if len(values) != len(DOMAIN) or any(type(v) is not int for v in values):
        raise ValueError("expected one integer per input")
    outputs = {}
    for (_, k), value in zip(DOMAIN, values):
        outputs.setdefault(k, set()).add(value)
    return any(len(distinct) > 1 for distinct in outputs.values())


def witness(values):
    """A concrete change of x at fixed k; for F, return both constant rows."""
    if not classify(values):
        return [values[0], values[4]]
    for i, (x, k) in enumerate(DOMAIN):
        for j, (y, h) in enumerate(DOMAIN):
            if h == k and values[i] != values[j]:
                return dict(k=k, x=[x, y], returns=[values[i], values[j]])


def driver_text(functions):
    declarations = "\n".join(f"int {name}(int, int);" for name in functions)
    table = ",\n".join(functions)
    inputs = ",".join("{%d,%d}" % p for p in DOMAIN)
    return f"""#include <stdio.h>
{declarations}
static int (*const tests[])(int, int) = {{
{table}
}};
static const int inputs[][2] = {{{inputs}}};
int main(void) {{
    const int n = (int)(sizeof tests / sizeof tests[0]);
    const int m = (int)(sizeof inputs / sizeof inputs[0]);
    for (int pass = 0; pass < 3; ++pass) {{
        for (int i=0; i<n; ++i) {{
            int t = pass == 1 ? n-1-i : (pass == 2 ? (i+17)%n : i);
            for (int j=0; j<m; ++j) {{
                int q = pass == 1 ? m-1-j : (pass == 2 ? (j+3)%m : j);
                int v = tests[t](inputs[q][0], inputs[q][1]);
                printf("%d %d %d %d\\n", pass, t, q, v);
            }}
        }}
    }}
    return 0;
}}
"""


def parse_result(keys, output):
    records = {}
    for line in output.splitlines():
        p, t, q, number = map(int, line.split())
        if not (0 <= p < 3 and 0 <= t < len(keys) and 0 <= q < len(DOMAIN)):
            raise ValueError(f"invalid runtime row {line}")
        if (p, t, q) in records:
            raise ValueError(f"duplicate runtime row {line}")
        records[p, t, q] = number
    if len(records) != 3 * len(keys) * len(DOMAIN):
        raise ValueError("incomplete runtime observations")
    result = {}
    for i, key in enumerate(keys):
        vals = [records[0, i, j] for j in range(len(DOMAIN))]
        for p in (1, 2):
            if vals != [records[p, i, j] for j in range(len(DOMAIN))]:
                raise ValueError(f"order-sensitive result for {key}, pass {p}")
        result[key] = vals
    return result


def compile_run(compiler, opt, sources, include, functions, extra=()):
    with tempfile.TemporaryDirectory(prefix="vf-run-") as tmp:
        driver = Path(tmp) / "driver.c"
        exe = Path(tmp) / "values"
        driver.write_text(driver_text(functions.values()), encoding="utf8")
        command = [
            compiler,
            *FLAGS,
            "-O" + opt,
            "-I",
            include,
            *extra,
            *sources,
            driver,
            "-lm",
            "-o",
            exe,
        ]
        subprocess.run(command, check=True, timeout=180)
        output = subprocess.check_output([exe], text=True, timeout=15)
        return parse_result(list(functions), output)


def observe(entries, compiler, opt, extra=()):
    result = {}
    sources = sorted(CASES / (item + ".c") for item in {r["item"] for r in entries.values()})
    sources.extend(CASES / f for f in SUPPORT_UNITS)
    for flag in ("0", "1"):
        names = {
            f"{pair}.{s}": pair.partition("@")[0] + "_" + s
            for pair in entries
            if pair.partition("@")[2] in ("", flag)
            for s in "ab"
        }
        data = compile_run(compiler, opt, sources, CASES, names, [*extra, "-DUSE_FIRST=" + flag])
        for key, values in data.items():
            if key in result and result[key] != values:
                raise ValueError(f"unexpected configuration dependence: {key}")
            result[key] = values
    return result


def validate(entries, observations, reference=None):
    truth = expected(entries)
    if truth.keys() != observations.keys():
        raise ValueError("runtime key set differs from catalog")
    wrong = [key for key in truth if classify(observations[key]) != truth[key]]
    if wrong:
        raise ValueError(f"label mismatch: {wrong}")
    if reference is not None and reference != observations:
        diff = [
            k for k in set(reference) | set(observations) if reference.get(k) != observations.get(k)
        ]
        raise ValueError(f"different return values: {sorted(diff)}")
