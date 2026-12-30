"""Pin all earlier inputs and require the same per-site behavior across the old panels."""
import re
from readback import catalog, digest, obj, sig
from receipts import experiment, open_archive
from audit_support import dump_trials, regression_trials
from audit_trials import stage_data
from test_controls import run as negative_controls


def history(folder, code):
    source=open_archive(catalog.evidence/'final.tar.xz')
    current=open_archive(folder/'final.tar.xz')
    plans,results,codes,pairs=stage_data(source,current,followup=True)
    # Older helper calls a single follow-up stage "r9". Verify the hashed
    # contents, not that internal label, against the actual snapshot.
    assert list(codes.values())==[code] and pairs==274
    tools=obj(current/'final-control/toolchain.json')
    assert tools==obj(source/'final-control/toolchain.json')
    for group in plans:
        for filename in ('plan.json','reference.json'):
            assert digest(source/group/filename)==digest(current/group/filename)
    for run in results:
        assert digest(source/run/'results.json')==digest(current/run/'results.json')
    controls=negative_controls(current)
    assert controls==30
    dumps=dump_trials(open_archive(folder/'dumps.tar.xz'),current,plans,code)
    assert dumps==obj(catalog.evidence/'summary.json')['dumps']
    sites={}
    for key,names in [('single',set(plans)-set(catalog.multi)), ('double',set(catalog.multi))]:
        sites[key]=dict(programs=sum(len(plans[n]) for n in names),
                        positions=sum(len(item['expected']) for n in names for item in plans[n].values()))
    assert sites==dict(single=dict(programs=110,positions=646),double=dict(programs=27,positions=96))
    return dict(sites=sites,pairs=pairs,negative_controls=controls,trees=dumps,tools=tools)


def regression(folder, code):
    version=folder.name[1:]
    previous=experiment.here/'evidence'
    old=open_archive(previous/'regression.tar.xz')
    result=regression_trials(old,obj(previous/'engine.json'),edition='9')
    bank=open_archive(folder/'regression.tar.xz')
    if version=='10':
        for k,h in obj(bank/'dependencies.json').items():assert digest(catalog.root.parent/k)==h
    tools=obj(bank/'executables.json')
    assert tools==obj(old/'executables.json') and tools['extractor']==code['native/clang-extractor/build/yasa-clang-extractor']
    for offset in range(0,303,15):
        f='regression/batch-%03d.json'%offset
        assert obj(bank/f)=={**obj(old/f),'engine':sig(code)},(folder.name,offset)
    tests={}
    prior={}
    logs=bank/'logs'
    for key in ('types','parser','analyzer','regression'):
        tag=key+version+('-direct' if (key,version)==('parser','10') else '')
        log=(logs/(tag+'.log')).read_text()
        assert int((logs/(tag+'.code')).read_text())==0
        if key=='types':assert 'tsc --noEmit' in log
        elif key=='regression':assert '303 programs in two modes with 1818 matching native executions' in log
        else:
            assert ' failing' not in log and ' pending' not in log
            counts=list(map(int,re.findall(r'(\d+) passing',log)))
            if version=='12' and key=='parser':
                assert counts==[188,255]
                paths=[]
                combined=''
                for suffix in 'ab':
                    base='parser12-'+suffix
                    paths.extend((logs/(base+'.files')).read_text().splitlines())
                    assert int((logs/(base+'.code')).read_text())==0
                    combined+=(logs/(base+'.log')).read_text()
                assert combined==log
                assert len(paths)==len(set(paths))==23 and sorted(paths)==sorted(obj(bank/'parser-files.json'))
                assert '1 passing' in (logs/'parser12-visible.log').read_text()
                assert '1 failing' in (logs/'parser12-sandbox.log').read_text()
                prior['parser12-interrupted']=int((logs/'parser12-interrupted.code').read_text())
                assert prior['parser12-interrupted']==143
            else:assert len(counts)==1
            tests[key]=sum(counts)
            if version=='13':
                files=(logs/(tag+'.files')).read_text().splitlines()
                d=obj(bank/(key+'-files.json'))
                assert sorted(files)==sorted(d)
                assert len(files)==len(set(files))=={'analyzer':7,'parser':23}[key]
                if key=='parser':
                    parent=open_archive(folder.parent/'r12/regression.tar.xz')
                    assert obj(parent/'parser-files.json')==d
    if version=='10':
        prior={name:int((logs/(name+'.code')).read_text()) for name in ['parser10','regression10-quota','pQuick']}
        assert prior=={'parser10':124,'regression10-quota':1,'pQuick':4}
    if version=='13':
        prior['parser13-first']=int((logs/'parser13-first.code').read_text())
        assert prior['parser13-first']==143
        assert 'clang++' in (logs/'parser13-blocked.log').read_text()
        assert (logs/'parser13-first.log').read_text().count('!')>=1
        prior['regression13-first']=int((logs/'regression13-first.code').read_text())
        assert prior['regression13-first']==143
        assert 'verified 240 of 303 both modes' in (logs/'regression13-first.log').read_text()
    assert tests==dict(parser={'10':439,'11':442,'12':443,'13':443}[version],
                       analyzer={'10':279,'11':281,'12':282,'13':284}[version])
    return dict(**{**result,'tests':tests},typecheck=True,executables=tools,prior_exit_codes=prior)
