"""Cross-check the frozen project receipts for the final Engine and both earlier versions."""
from collections import Counter
from pathlib import Path
import sys
from bundle import Pack
from reference import here,digest
from recheck import obj
from sourcecheck import summary
from projects import project,hashes,targets,by
from fields import rounds

def latest(p):return 'beh10serial' if p=='exr' else 'beh10real'

def package(data):
    pack=Pack()
    pack.include(data,data/'dec20/scope21.json')
    for name in targets:
        run=latest(name)
        src=data/run
        for f in ('inputs.sha','mapper.sha'):
            if run+'/'+f not in pack.assets:pack.include(data,src/f)
        pack.include(data,src/name/'manifest.json')
        pack.include(data,src/'audit'/(name+'.json'))
        for suffix in ('packed.json','hashes.json','out','db.sha','strict.code','targets.json','time'):
            pack.include(data,src/(name+'.'+suffix))
        for kind in ('single','structure'):
            pack.include(data,data/'review'/f'{run}-{kind}-{name}.json')
        pack.add('origins/'+name+'.json',data/'behavior/origins'/(name+'.json'))
    for f in ('exr/manifest.json','exr.packed.json','mapper.sha','inputs.sha','exr.db.sha','exr.log'):
        pack.include(data,data/'beh10exr'/f)
    for p in (data/'dec20').glob('*beh10*.log'):
        pack.add('logs/'+p.name,p.read_bytes().replace(str(here.parents[3]).encode(),b'$ROOT'))
    pack.save(here.parent/'evidence/export-final.tar.xz')

def prior_attempt(root,scope,code):
    hashes(scope,'exr','beh10exr',root,code)
    manifest=obj(root/'beh10exr/exr/manifest.json')
    rows=by(manifest['results'],'entryId')
    assert list(rows)==scope['entries'] and len(rows)==135
    key,=[k for k,r in rows.items() if r['exitCode']]
    error=rows[key]
    assert error['status']=='failed' and not error['output'] and '-122' in error['error']
    assert error['sourceFile'].endswith('/ImfDwaCompressor.cpp')
    assert error['error'] in (root/'beh10exr/exr.log').read_text()
    assert obj(root/'beh10exr/exr.packed.json').keys()==set(rows)-{key}
    return dict(success=134,total=135,error=error['error'],unit=key)

def check(root,behavior,earlier,stats):
    assert digest(root/'dec20/scope21.json')==digest(earlier/'dec20/scope21.json')
    source=obj(root/'dec20/scope21.json')['projects']
    version=obj(behavior/'check10-auto-dev/run.json')['engine']
    previous=obj(earlier/'fields.json')
    out={}
    totals=Counter()
    locations=Counter()
    diagnoses=Counter()
    for p,_,v9 in rounds(root):
        run=latest(p)
        meta=obj(root/'origins'/(p+'.json'))
        result=project(root,p,run,version,source[p],meta)
        prior=stats['projects'][p]
        for key in ('units','c','cpp','cPartial','cppPartial','partial','syntax','strictExit','gaps',
                    'observedKeys','native','cliFallback','witnesses','writeSites','occurrences'):
            assert prior[key]==result[key],(p,key)
        for uid,entry in meta.items():
            assert entry['counts']==previous[p][v9][uid]['counts']
        mapped=summary(meta,obj(root/run/(p+'.packed.json')))
        assert mapped['units']<=result['cpp']
        locations.update(mapped)
        for key in ('units','c','cpp','cPartial','cppPartial','partial','native','cliFallback',
                    'syntax','normalizedEqual','bindingChecked','occurrences'):
            totals[key]+=result[key]
        diagnoses.update(result['gaps'])
        totals['witnesses']+=len(result['witnesses'])
        totals['strictPass']+=int(result['strictExit']==0)
        out[p]=dict(**result,constructorLocations=mapped)
    assert totals['units']==totals['normalizedEqual']+totals['bindingChecked']
    assert diagnoses==stats['diagnostics']
    return dict(totals=dict(totals),projects=out,constructorLocations=dict(locations),
                diagnostics=dict(diagnoses),firstAttempt=prior_attempt(root,source['exr'],version))

if __name__=='__main__':package(Path(sys.argv[1]).resolve())
