"""Four post-freeze examples. Within a pair only the second array's origin changes."""
from pathlib import Path
import hashlib, json, os, subprocess, sys
from oracle import header
from samples import D, run, matches

C = """
int main(void) {
    char *a[4] = {0, 0, 0, 0}, *b[4] = {0, 0, 0, 0};
    char **writer = a + 1;
    char **reader = ORIGIN + 3;
    *writer++ = mark_value();
    observe_value(reader[-2]);
    observe_value(a[1]);
    observe_value(b[1]);
    observe_value(*writer);
    reader[-2] = 0;
    observe_value(a[1]);
    observe_value(b[1]);
    *writer = mark_value();
    observe_value(*(reader - 1));
    observe_value(a[2]);
    observe_value(b[2]);
    return 0;
}
"""
CPP = """
struct Span {
    char **data;
    char *&at(int n) const { return data[n + 1]; }
};
int main() {
    char *a[4] = {}, *b[4] = {};
    Span w{a};
    int i = 0;
    char *&r = w.at(i++);
    w.data = ORIGIN;
    r = mark_value();
    auto copy = r;
    observe_value(a[1]);
    observe_value(b[1]);
    observe_value(w.at(0));
    w.at(0) = nullptr;
    observe_value(r);
    observe_value(copy);
    w.at(i) = mark_value();
    observe_value(a[2]);
    observe_value(b[2]);
    observe_value(r);
    observe_value(w.at(1));
    observe_value(w.at(2));
}
"""
pairs = {'c':(C,'110000110','010010010'), 'cpp':(CPP,'1010110010','1001101110')}

def programs():
    for lang,(body,same,distinct) in pairs.items():
        assert body.count('ORIGIN')==1
        for name,key,bits in [('same','a',same),('other','b',distinct)]:
            assert body.count('observe_value(')==len(bits)
            yield name+'-'+lang, header+body.replace('ORIGIN',key), bits

def compile_check(folder):
    receipts={}
    for case,code,bits in programs():
        c=case.endswith('-c')
        src=folder/(case+('.c' if c else '.cpp'))
        src.write_text(code)
        output=folder/case
        observed=[]
        for opt in ('-O0','-O2'):
            flags=[os.environ['CC' if c else 'CXX'],'-std=c11' if c else '-std=c++17',opt]
            subprocess.run([*flags,src,'-o',output],check=True,timeout=45)
            observed.append(subprocess.check_output([output],text=True,timeout=5))
        assert observed==[bits,bits],(case,bits,observed)
        receipts[case]=dict(expected=bits,compiled=observed,sha256=hashlib.sha256(src.read_bytes()).hexdigest())
    return receipts

if __name__=='__main__':
    mode=sys.argv[1]
    dest=D/sys.argv[2]
    assert dest.parent==D and dest.resolve()==dest
    dest.mkdir()
    if mode=='native':
        result=compile_check(dest)
    elif mode=='replay':
        engine=Path(sys.argv[3]).resolve()
        result=[run(engine,dest,case,code,bits) for case,code,bits in programs()]
    else:
        raise ValueError(mode)
    (dest/'results.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result))
    if mode=='replay' and not all(map(matches,result)):
        raise SystemExit(3)

