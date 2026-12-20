"""Rebuild our toy programs from the local Python generators, never from an archive.
A fresh scratch directory per program prevents any UAST or report reuse.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse,os,subprocess
from reference import here,digest,native,room,job_count,save,support
from recheck import sig,obj,case_check,graph_check
from anchors import check_label
import cases,transfer,interactions,holdout,integer_cases,units,headers,timeline,paired_cases
import paired,multifile,numeric,compare,control

sample={'dev':'pointer-steps-c','move':'return-and-write-c','combo':'aggregate-assign-cpp',
 'units':'ref-result_1','blind':'write-via-selected-c','headers':'header-default-6-cpp',
 'numbers':'counted-reorder-c','unseen':'copy-body-1-cpp','visits':'copy-5-c','permutations':'perm-2031-cpp',
 'twins':'pair-equal-10-cpp'}

def generate():
    for g,fn in [('dev',cases.development),('move',transfer.transfer),('combo',interactions.interactions),('blind',holdout.holdout)]:
        for name,(text,positions) in fn():
            lang=name.rsplit('-',1)[1]
            yield g,name,{'main.'+lang:text},dict(lang=lang,expected=''.join(positions.values()),sites=list(positions))
    for n,files,expected in units.builds():
        main,=[k for k in files if k.startswith('main.')]
        lines=[i for i,line in enumerate(files[main].splitlines(),1) if 'observe_value(' in line]
        for i in (0,1):
            yield 'units',n+'_'+str(i),files,dict(offset=i,expected=expected[i],sites=lines,main=main)
    for name,text,header,rec in headers.examples():
        yield 'headers',name,{'main.cpp':text,'cells.hpp':header},rec
    for group,n in [('numbers','readback'),('unseen','unseen')]:
        for name,lang,text,e in integer_cases.programs(n):
            yield group,name,{'main.'+lang:text},dict(lang=lang,expected=[[i,v] for i,v in e])
    for group,n in [('visits','initial'),('permutations','permutations4')]:
        for name,rec in timeline.generate(n).items():
            yield group,name,{'main.'+rec['lang']:rec.pop('text')},rec
    for name,lang,text,pairs in paired_cases.cases():
        yield 'twins',name,{'main.'+lang:text},dict(lang=lang,pairs=pairs,sites=[p[0] for p in pairs],
                                                 expected=''.join(p[1] for p in pairs))

def compile_reference(suite,g,n,item,files,values):
    root=suite/(n.split('_')[0] if g=='units' else n)
    src=root if values else root/'src'
    src.mkdir(parents=True)
    for f,text in files.items():
        assert Path(f).name==f
        (src/f).write_text(text)
    hashes={k:digest(src/k) for k in files}
    if g=='units':item['files']=hashes
    else:item['sha']=hashes['main.'+item['lang']]
    if values:
        (suite/'output.c').write_text(numeric.helper)
        _,trials=numeric.ground(suite,n,item)
    else:
        (suite/'support.c').write_text(support+(numeric.helper if g=='twins' else ''))
        if g=='twins':_,trials=paired.one(suite,n,item)
        elif g=='units':_,trials=multifile.check_native(suite,n,item)
        else:
            native(suite,n,item)
            trials=obj(root/'reference.json')['trials']
    assert len(trials)==3 and len({t['output'] for t in trials})==1
    return src,dict(sources=hashes,compilers=trials)

def replay(job,engine,observed,work,mode):
    g,n,files,original=job
    item=dict(original)
    seq=g in ('visits','permutations')
    values=seq or g in ('numbers','unseen')
    room(work)
    with TemporaryDirectory(dir=work) as tmp:
        base=Path(tmp)
        group=base/g
        out=base/mode
        out.mkdir()
        src,record=compile_reference(group,g,n,item,files,values)
        case=out/n
        if values:
            ans=numeric.run_case(group,observed,out,n,item,mode,timeline.assess if seq else numeric.assess)
            assert ans['actual']==ans['expected'] and ans['ordered'] and not ans['unresolved'] and not ans['wrong']
            assert ans['status']=='complete'
            source=str(src/('main.'+item['lang']))
            (base/'clean').mkdir()
            control.no_observer(base,engine,base/'clean',(mode,g,n,item['lang'],item['sha']),mode=='off')
            report=case/'report'
            other=base/'clean'/mode/n/'report'
            result=control.measured(report,source,str(report))
            assert sig(result)==sig(control.measured(other,source,str(other)))
            if not seq:case_check(base,mode,g,n,item,mode)
            record.update(values=ans['actual'],control=True)
        else:
            if g=='twins':
                ans=paired.analyze(group,engine,observed,out,mode,n,item)
                actual=ans['numeric']
                assert actual['expected']==actual['actual'] and actual['ordered'] and not actual['unresolved']
                record.update(values=actual['actual'],control=True)
            elif g=='units':ans=multifile.run(engine,group,out,n,item)
            else:ans=compare.run(engine,group,out,n,item)
            assert not ans['wrong'] and not ans['gaps'] and not ans['repeats'] and ans['actual']==ans['expected']
            record.update(markers=ans['actual'])
            case_check(base,mode,g,n,item,mode)
            extra={'cells.hpp':src/'cells.hpp'} if g=='headers' else None
            record['steps']=0
            for label in 'ab':
                counts,errors=check_label(base,case,g,n,item,label,False,extra)
                assert not errors
                record['steps']+=counts['located']
                if g=='twins':
                    source=str(src/('main.'+item['lang']))
                    report=case/label
                    seen=case/('seen-'+label)
                    assert sig(control.measured(report,source,str(report),expect_paths=True))==sig(
                           control.measured(seen,source,str(seen),expect_paths=True))
        assert record['sources']=={k:digest(src/k) for k in files}
        return dict(group=g,case=n,**record)

def run(engine,work,jobs,modes):
    room(work)
    before=compare.signature(engine)
    copy=work/'engine'
    patch=numeric.prepare(engine,copy)
    receipt=dict(engine=sig(before),observer=patch['observer'],observedWorker=patch['observedWorker'],
                 tools={program:subprocess.check_output([program,'--version'],text=True).splitlines()[0]
                        for program in ['clang','clang++','gcc','g++','node']},passes={})
    assert len(jobs)==len(set((g,n) for g,n,*_ in jobs))
    for mode in modes:
        os.environ['BEHAVIOR_EXPORT']=mode
        with ThreadPoolExecutor(max_workers=job_count()) as pool:
            results=list(pool.map(lambda job:replay(job,engine,copy,work,mode),jobs))
        receipt['passes'][mode]=results
        print(mode,len(results),'program builds and',len(results)*3,'native executions passed',flush=True)
        assert compare.signature(engine)==before
        assert compare.signature(copy)=={**before,str(numeric.worker):patch['observedWorker']}
        assert digest(copy/numeric.observer)==patch['observer']
    if len(modes)==2:assert receipt['passes']['auto']==receipt['passes']['off']
    return receipt

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--engine',type=Path,default=here.parents[3]/'engine')
    parser.add_argument('--out',type=Path,help='new JSON receipt, must not already exist')
    parser.add_argument('--all',action='store_true',help='run all builds instead of 11 examples')
    parser.add_argument('--also-cli',action='store_true',help='repeat using the non-native Clang export')
    args=parser.parse_args()
    if args.out and args.out.exists():parser.error('choose an unused receipt path')
    tools=here.parents[3]/'runtime/llvm-23.1.8/bin'
    if tools.is_dir():os.environ['PATH']=str(tools)+os.pathsep+os.environ['PATH']
    os.environ.update(CC='clang',CXX='clang++')
    os.environ.pop('VALUE_TRACE_FILE',None)
    jobs=[t for t in generate() if args.all or sample[t[0]]==t[1]]
    assert len(jobs)==(303 if args.all else len(sample))
    with TemporaryDirectory() as t:
        result=run(args.engine.resolve(),Path(t),jobs,['auto','off'] if args.also_cli else ['auto'])
    if args.out:save(args.out,result)

if __name__=='__main__':main()
