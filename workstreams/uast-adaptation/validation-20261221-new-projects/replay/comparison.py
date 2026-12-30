"""A separate, disposable Engine copy for an option-compatibility check."""
from pathlib import Path
import argparse
import difflib
import shutil
from scope import FINAL, digest, sig, signature, save, sha

OPTIONS = ('-ffp-model=precise', '-mlzcnt', '-mf16c', '-mfpmath=sse')
PATH = 'src/engine/parser/c-family/compiler-export-options.ts'


def expanded(text):
    anchor = "        /^-ffp-contract=(?:off|on|fast)$/.test(arg) ||"
    assert text.count(anchor)==1
    line = '        ' + ' || '.join(f"arg === '{arg}'" for arg in OPTIONS) + ' ||'
    return text.replace(anchor, line+'\n'+anchor)


def compare(engine, work, name, isolated):
    if not isolated:
        assert sig(signature(engine)) == FINAL
        return engine, FINAL, name, work/'receipts'/name
    assert name=='jolt'
    dest=work/'option-check'
    receipt=work/'receipts'/name/'compat'
    receipt.mkdir(exist_ok=True)
    old=(engine/PATH).read_text()
    text=expanded(old)
    base=signature(engine)
    assert sig(base)==FINAL
    expected={**base,PATH:sha(text.encode())}
    if not dest.exists():
        dest.mkdir()
        for f in ('deps','native','resource','node_modules'):
            (dest/f).symlink_to((engine/f).resolve(strict=True),target_is_directory=True)
        for f in ('tsconfig.json','package.json'):
            shutil.copyfile(engine/f,dest/f)
        shutil.copytree(engine/'src',dest/'src')
        (dest/PATH).write_text(text)
        patch=''.join(difflib.unified_diff(old.splitlines(True),text.splitlines(True),'a/'+PATH,'b/'+PATH))
        (receipt/'comparison.patch').write_text(patch)
        save(receipt/'variant.json', dict(base=FINAL,engine=sig(expected),file=PATH,before=base[PATH],
            after=expected[PATH], options=OPTIONS, patch=digest(receipt/'comparison.patch')))
    assert signature(dest)==expected
    return dest,sig(expected),name+'-compat',receipt


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    a=p.parse_args()
    print(compare(Path('engine').resolve(),a.work.resolve(),'jolt',True))
