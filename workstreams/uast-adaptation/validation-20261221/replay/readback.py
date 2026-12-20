"""Freeze and measure independent driver programs. No engine code is changed in place."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import planes
import crossings
import vision
import fields
import boundaries
import glib_cases
import aliases12
import raster
import qualifiers

if not __debug__:
    raise SystemExit('Enable Python assertions')
here = Path(__file__).resolve().parent
older = here.parent.parent/'validation-20261220-references'
sys.path.insert(0, str(older/'opensubdiv'))
from experiment import digest, sha, obj, sig, save, numeric, signature, room, catalog
from measure import command, identifiers
from recheck import tree_check, graph_check


def programs(module):
    for name,lang,src,expected in module.generate():
        item = dict(lang=lang, sha=sha(src.encode()), expected=expected,
                    external=planes.header if '#include "ImfMisc.h"' in src else None)
        if module in (vision,glib_cases,raster):
            item.update(installed=module.library, digest=module.header)
        yield name, src, item


def flags(item, directory):
    if item.get('installed') == raster.library:
        return ['-DHAVE_CONFIG_H','-isystem',str(directory/'leptonica/src'),'-isystem',str(directory/'leptonica-build/src')]
    if item.get('installed') == glib_cases.library:
        return ['-isystem',str(directory),'-isystem','/usr/lib/x86_64-linux-gnu/glib-2.0/include',
                '-isystem','/usr/include/sysprof-6','-pthread']
    if item.get('installed') == vision.library:
        return ['-DNDEBUG', '-isystem', str(directory)]
    if item['external']:
        return [part for sub in planes.project_paths for part in ('-isystem', str(directory/sub))]
    return []


def native(case):
    f, name, item, options = case
    path = f/name/('main.' + item['lang'])
    assert digest(path)==item['sha']
    trials=[]
    with TemporaryDirectory(dir=f.parent) as t:
        tmp=Path(t)
        helper = tmp/('observe.' + item['lang'])
        helper.write_bytes((f/'helper.c').read_bytes())
        for clang, opt in [(True,'-O0'), (True,'-O2'), (False,'-O2')]:
            driver = ('clang' if item['lang']=='c' else 'clang++') if clang else ('gcc' if item['lang']=='c' else 'g++')
            args = [numeric.standard(item['lang']), opt, '-Wall', '-Wextra', '-Werror', '-pedantic-errors', *options]
            subprocess.run([driver,*args,str(path),str(helper),'-o','app'],cwd=tmp,timeout=60,check=True)
            actual = subprocess.check_output(['./app'],cwd=tmp,timeout=5,text=True)
            assert actual==''.join('%d %d\n'%tuple(row) for row in item['expected']),(name,actual,item)
            trials.append(dict(driver=driver,arguments=args,output=actual))
    return name,trials


def freeze(directory, projects, module, jobs):
    directory.mkdir()
    (directory/'helper.c').write_text(numeric.helper)
    cases = {}
    commands = []
    for name, src, item in programs(module):
        case = directory/name
        case.mkdir()
        assert name not in cases and all(c['sha']!=item['sha'] for c in cases.values())
        (case/('main.'+item['lang'])).write_text(src)
        if item.get('installed'):
            assert digest(projects/item['installed']) == item['digest']
        if item['external']:
            original=projects/'exr/src/lib/OpenEXR/ImfMisc.h'
            assert digest(original)==item['external']
            (case/'ImfMisc.h').write_bytes(original.read_bytes())
            assert all((projects/s).is_dir() for s in planes.project_paths)
        cases[name]=item
        commands.append((directory,name,item,flags(item,projects)))
    save(directory/'plan.json',dict(module=module.__name__,generator=digest(Path(module.__file__)),
        support=digest(directory/'helper.c'),cases=cases,projectRoot=str(projects)))
    print(module.__name__,len(cases),'cases, plan',digest(directory/'plan.json'),flush=True)
    with ThreadPoolExecutor(jobs) as pool:
        reference=dict(pool.map(native,commands))
    save(directory/'reference.json',dict(plan=digest(directory/'plan.json'),trials=reference))
    print('Matching native runs',sum(len(v) for v in reference.values()),flush=True)


def make_inputs(src, path, name, item, projects):
    lang=item['lang']
    args=['clang' if lang=='c' else 'clang++',numeric.standard(lang),*flags(item,projects),'-c',str(src)]
    entry=dict(file=str(src),directory=str(src.parent),arguments=args)
    save(path/'compile_commands.json',[entry])
    save(path/'profile.json',dict(version=1,profileId=name,units=[dict(entryId=identifiers(entry),domainId=name)]))
    save(path/'rules.json',[dict(checkerIds=['taint_flow_c_cpp_input'],sources={},sinks={})])


def retain(path):
    # Only large scratch files in a fresh report directory created by this run.
    # Keep the original evidence files used by the verifier unmodified.
    import zlib
    for name in ('compiler-ast.json','unit.ii','unit.i','source-map.json','declarations.json','project.txt','prepared.json',
                 'native/tree.json','native/metadata.json'):
        source=path/name
        if not source.is_file() or source.is_symlink() or source.stat().st_size < 200000:continue
        dest=path/(name+'.zlib')
        blob=source.read_bytes()
        with dest.open('xb') as f:
            f.write(zlib.compress(blob,level=1))
        if zlib.decompress(dest.read_bytes())!=blob or source.read_bytes()!=blob:
            raise RuntimeError('Round trip failed for '+str(source))
        source.unlink()


def measure(task):
    folder, engine, copy, directory, name, item, projects, mode, paired, compact = task
    src=folder/name/('main.'+item['lang'])
    assert digest(src)==item['sha']
    if item.get('installed'):
        assert digest(projects/item['installed']) == item['digest']
    if item['external']:
        assert digest(src.parent/'ImfMisc.h')==item['external']
    case=directory/mode/name
    case.mkdir()
    make_inputs(src,case,name,item,projects)
    for key,target in [('observed',copy),('control',engine)][:2 if paired else 1]:
        room(case)
        dest=case/key
        dest.mkdir()
        env=dict(os.environ)
        env.pop('VALUE_TRACE_FILE',None)
        report=dest/'report'
        trace=dest/'measure.jsonl'
        if key=='observed':
            env['VALUE_TRACE_FILE']=str(trace)
        args=command(src,case,mode,report)
        with (dest/'log').open('x') as log:
            result=subprocess.run(args,cwd=target,env=env,stdout=log,stderr=log,timeout=200)
        save(dest/'request.json',dict(command=args,returncode=result.returncode))
        assert result.returncode in (0,2),(name,mode,key,(dest/'log').read_text()[-450:])
        meta=obj(report/'analysis-manifest.json')
        unit,=meta['units']
        assert unit['frontend']['actual']==('native' if mode=='auto' else 'cli')
        assert meta['status'] in ('partial','complete') and not meta['diagnostics']
        tree=obj(report/'units'/unit['unitId']/'uast.json')
        gaps=tree['_meta']['clangBackend']['unsupported']
        tree_check(tree,str(src),gaps)
        # The worker also reports dynamic initialization in external headers.
        # This is distinct from the converter's per-node diagnostics.
        diag = [dict(code='clang_conversion_partial',message=f'{k}: {v}') for k,v in gaps.items()]
        if item.get('installed'):
            extra = unit['diagnostics'][len(diag):]
            assert all(d == dict(code='unsupported_cpp_semantics',message='CXXConstructExpr') for d in extra)
            diag += extra
        assert unit['diagnostics']==diag
        assert (meta['status']=='partial')==bool(diag)==(result.returncode==2)
        graph_check(obj(report/'callgraph.json'),name,str(src),[i for i,_ in item['expected']],True)
        assert trace.exists()==(key=='observed')
        if key=='observed':
            row=numeric.assess(item,numeric.decode(trace),str(src))
            assert row['ordered']
            save(dest/'result.json',row)
            print(mode,name,meta['status'],len(row['wrong']),'wrong',[v for _,v in row['actual']],gaps,flush=True)
        if compact:
            unit_dir=report/'units'/unit['unitId']
            retain(unit_dir)
            # Reclaim only after retain() verified its own round-trip. An
            # independent cleanup job can race with the compression check.
            if compact=='minimal' and name not in ('mat-element','g-last-c','g-last-cpp'):
                for source in ['compiler-ast.json','unit.ii','unit.i','source-map.json','declarations.json',
                               'project.txt','prepared.json','native/tree.json','native/metadata.json']:
                    path=unit_dir/(source+'.zlib')
                    if path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(unit_dir.resolve()):
                        path.unlink()
    assert digest(src)==item['sha']
    return name,row


def run(folder,directory,engine,jobs,modes,paired,selection=None,compact=False):
    plan=obj(folder/'plan.json')
    assert digest(folder/'plan.json')==obj(folder/'reference.json')['plan']
    directory.mkdir()
    code=signature(engine)
    with TemporaryDirectory(dir=directory) as tmp:
        copy=Path(tmp)/'engine'
        patch=numeric.prepare(engine,copy)
        save(directory/'worker.json',patch)
        selected=selection or list(plan['cases'])
        assert len(set(selected))==len(selected)
        save(directory/'run.json',dict(plan=digest(folder/'plan.json'),modes=modes,paired=paired,selection=selected))
        for mode in modes:
            (directory/mode).mkdir()
            tasks=[(folder,engine,copy,directory,name,plan['cases'][name],Path(plan['projectRoot']),mode,paired,compact) for name in selected]
            with ThreadPoolExecutor(jobs) as pool:
                results=dict(pool.map(measure,tasks))
            save(directory/(mode+'.json'),results)
            print(mode,'total',sum(len(r['wrong']) for r in results.values()),'wrong of',
                  sum(len(r['expected']) for r in results.values()),flush=True)
        assert signature(copy)=={**code,str(numeric.worker):patch['observedWorker']}
        assert digest(copy/numeric.observer)==patch['observer'] and code==signature(engine)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('inputs',type=Path)
    suites=dict(planes=planes,crossings=crossings,vision=vision,fields=fields,boundaries=boundaries,
                glib=glib_cases,aliases=aliases12,raster=raster,qualifiers=qualifiers)
    p.add_argument('--cases', choices=suites, default='planes')
    p.add_argument('--freeze',type=Path,help='root of the unpacked project and configured build')
    p.add_argument('--engine',type=Path,default=Path('engine'))
    p.add_argument('--out',type=Path)
    p.add_argument('--jobs',type=int,default=2,choices=(1,2,3,4))
    p.add_argument('--mode',choices=catalog.modes,action='append')
    p.add_argument('--only',nargs='+')
    p.add_argument('--observed-only',action='store_true')
    compact=p.add_mutually_exclusive_group()
    compact.add_argument('--compact',action='store_true',help='compress bulky intermediate trees after each analysis')
    compact.add_argument('--minimal',action='store_const',const='minimal',dest='compact',
                         help='release large compiler scratch after verification, preserving UAST and results')
    a=p.parse_args()
    if not a.freeze and not a.out:p.error('specify --freeze and/or --out')
    if a.freeze:freeze(a.inputs.resolve(),a.freeze.resolve(),suites[a.cases],a.jobs)
    if a.out:run(a.inputs.resolve(),a.out.resolve(),a.engine.resolve(),a.jobs,a.mode or catalog.modes,not a.observed_only,a.only,a.compact)
