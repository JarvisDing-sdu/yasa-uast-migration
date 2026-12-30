"""Compare C++ template owners against their separately encoded ABI symbols."""
import sys, json, re, subprocess
from events import D,sha
from locals import write
if not __debug__:raise RuntimeError('enable assertions')

def key(s):
    # Preserve spaces separating words, e.g. "unsigned long".
    return re.sub(r'\s*([<>,:&])\s*', r'\1', s)

def contains(name,s):
    return ' '+key('kj::_::'+name+'::apply<') in key(s).replace('*kj::','* kj::')

def validate(stage):
    root=D/'capnp/c++/src/kj'
    data=json.loads((D/'review'/(stage+'-packs.json')).read_bytes())
    sources={p:sha((root/p).read_bytes()) for p in ('async-inl.h','memory.h')}
    lines=(root/'memory.h').read_text().splitlines()
    assert lines[173:175]==['template <typename T, typename StaticDisposer = decltype(nullptr)>','class Own;']
    cases=[(r['entry'],c,m) for r in data['results'] for c,_,methods in r['instances'] for m in methods]
    assert len(cases)==len({(k,m) for k,c,m in cases})==94
    run=subprocess.run(['c++filt'],input=''.join(m+'\n' for k,c,m in cases),text=True,
                       capture_output=True,timeout=10,check=True)
    owners=[]
    for (entry,name,m),s in zip(cases,run.stdout.splitlines(),strict=True):
        assert m.startswith('_Z') and s.startswith('void* kj::_::GetFunctorStartAddress<')
        scope=s.split('::apply<',1)[0]+'::apply<'
        if contains(name,scope):
            proof='verbatim'
        else:
            # Only reconcile this library's independently checked default,
            # and only when the Clang spelling names this template.
            assert name.count('kj::Own<')==scope.count('kj::Own<')==1
            assert key(scope).count(',decltype(nullptr)>')==1
            assert contains(name,key(scope).replace(',decltype(nullptr)>','>'))
            proof='confirmed-default'
        assert not contains('GetFunctorStartAddress<?>',scope)
        owners.append(dict(entry=entry,symbol=m,owner=name,abi=scope,proof=proof))
    write(D/'review'/(stage+'-owners.json'),dict(sources=sources,methods=owners))
    print(stage,len(owners),sum(m['proof']=='verbatim' for m in owners))

if __name__=='__main__':validate(sys.argv[1])
