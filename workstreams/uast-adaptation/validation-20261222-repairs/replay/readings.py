"""Generate the offline, per-readout view from the already checked CSV and input texts."""
from collections import defaultdict
import argparse
import csv
import json
from pathlib import Path

from benchmark import obj
from evidence import DEST,open_bank

LABELS = dict(hdf5='HDF5',assimp='Assimp',libxmp='libxmp',sndfile='libsndfile',
              openal='OpenAL Soft',jolt='Jolt Physics',controls='原有最小对照',extra='新增边界样例')


def render(folder):
    data = obj(folder/'summary.json')
    bank = open_bank(folder/'evidence',['project-c','project-cpp','control'])
    samples = defaultdict(list)
    for point in csv.DictReader((folder/'values.csv').read_text().splitlines()):
        samples[point['group'],point['program']].append(point)
    assert sum(map(len,samples.values()))==data['readouts']['all']['points']
    by_group = {}
    for group,title in LABELS.items():
        cases = {}
        for (name,case),rows in samples.items():
            if name!=group:
                continue
            base = bank/group
            if group not in ('controls','extra'):
                base = base/'samples'
            source = (base/case/('main.'+rows[0]['lang'])).read_text()
            entry,=obj(base/case/'compile_commands.json')
            work = Path(entry['file']).parents[4] if group not in ('controls','extra') else None
            if work:
                source = source.replace(str(work/'srcset'/group/'src')+'/', '')
            lines = source.splitlines()
            for row in rows:
                assert 'observe_integer(' in lines[int(row['line'])-1]
            cases[case]=dict(source=lines,points=rows)
        assert len(cases)==data['readouts'][group]['programs']
        by_group[group]=dict(title=title,cases=cases)
    raw = json.dumps(dict(stats=data['readouts'],groups=by_group),ensure_ascii=False,separators=(',',':'))
    return HTML.replace('@@DATA@@',raw.replace('<',r'\u003c'))


HTML = r'''<!doctype html>
<html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'">
<title>调用之后，变量里是什么值？ · YASA C/C++</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f6f7f4;color:#182f3b;font:16px/1.6 system-ui,sans-serif}
main{max-width:1170px;margin:auto;padding:34px 30px 50px}header,.buttons,.row,nav{display:flex;align-items:center;flex-wrap:wrap;gap:12px}
header{justify-content:space-between;font-size:14px;padding-bottom:13px;border-bottom:1px solid #d4ddde}
b{color:#007362}a{color:#165f70;text-underline-offset:4px}
h1{font-size:clamp(27px,3vw,40px);letter-spacing:-.02em;line-height:1.3;margin:26px 0 7px}
p{margin:6px 0 14px;color:#455e68}h2{font-size:19px;line-height:1.4;margin:0 0 13px}
.stats{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));margin:22px 0;background:#143542;color:#fff}
.stats div{padding:15px 22px;border-right:1px solid #497080}.stats small{display:block;color:#cbdfdf;font-size:14px}
.stats strong{font:600 27px/1.6 system-ui;font-variant-numeric:tabular-nums}
.row{justify-content:space-between;margin:22px 0 12px}
select,button{font:inherit;padding:7px 10px;background:white;border:1px solid #b6c9cd;border-radius:5px;max-width:100%;color:inherit}
button{cursor:pointer;font-size:14px}button:hover,button:focus-visible{background:#e1f2ee}label{color:#294c5f;font-size:14px;max-width:100%}
.panel{display:grid;grid-template-columns:1fr 1.15fr;background:white;border:1px solid #dbe1e2}
section{padding:20px;min-width:0}section+section{border-left:1px solid #dbe1e2}
pre{margin:0;overflow:auto;background:#f2f5f6;padding:12px 0;font:13px/1.75 ui-monospace,monospace;tab-size:2}
pre span{display:block;padding:0 10px;white-space:pre-wrap;overflow-wrap:anywhere}pre i{font-style:normal;color:#59717a;user-select:none}
pre .selected{background:#d5f0e8;border-left:3px solid #007362;padding-left:7px}
table{border-collapse:collapse;width:100%;white-space:nowrap;font-size:14px;text-align:right;font-variant-numeric:tabular-nums}
th,td{padding:9px 7px;border-bottom:1px solid #dce5e8}th{font-weight:500;color:#4b636f}
td:first-child,th:first-child{text-align:left}td:first-child{font-family:ui-monospace,monospace}
tr.picked td{background:#e0f3ed}tr button{font:inherit;border:none;padding:1px 3px;background:transparent;text-decoration:underline;text-underline-offset:4px}
.old{color:#9a3a20}.new{color:#006458;font-weight:600}
.details{font-size:14px}.scroll{overflow:auto}.note{padding:11px 14px;background:#edf4f2;border-left:3px solid #20856d;margin:15px 0 0}
footer{font-size:14px;margin-top:17px}.tag{display:inline-block;color:#57717b;font-size:13px;font-weight:400}
@media(max-width:890px){main{padding:18px 15px}.panel{display:block}section+section{border:0;border-top:1px solid #dbe1e2}
.stats div{padding:10px}.stats strong{font-size:21px}.buttons{gap:6px}section{padding:14px}}
@media(max-width:550px){.stats{grid-template-columns:1fr}.stats div{display:flex;align-items:center;justify-content:space-between}
nav,label,select{width:100%}.row{gap:8px}.buttons button{font-size:13px}th,td{font-size:13px;padding:8px 4px}}
</style>
<main><header><b>YASA　·　C / C++ 语义回归</b><div>2026.12.22　 <a href="README.md">实验说明</a>　 <a href="values.csv">读数表</a></div></header>
<h1>调用之后，变量里是什么值？</h1>
<p>把 YASA 的静态读数与编译运行的结果逐处比较。顶部只统计修复前后都能分析的五个库，其他组可在下方选择。</p>
<div class="stats" id="stats"></div>
<div class="row">
<nav><label>项目或对照组　<select id="group"></select></label><label>程序　<select id="sample"></select></label></nav>
<div class="buttons"><button id="demo1">数组写回</button><button id="demo2">引用返回</button><button id="demo3">指针后移</button></div></div>
<div class="panel">
<section><h2 id="title"></h2><pre id="code"></pre><p class="details">调用程序省去了头文件路径中的临时目录前缀。点表中变量名，可定位到对应的源码行。</p></section>
<section><h2>逐处读数　<span id="stage" class="tag"></span></h2>
<div class="scroll"><table><thead><tr><th>变量</th><th>调用前</th><th>实测</th><th>修复前</th><th>原生</th><th>命令行</th></tr></thead><tbody id="readings"></tbody></table></div>
<p id="note" class="note" aria-live="polite"></p><p class="details">“实测”来自编译运行。最后两列是修复后 YASA 的静态读数，分别通过原生提取器和 Clang 命令行获取 AST。“未知”表示分析器没能确定该值。“—”表示未测。调用前一列来自额外执行的对照程序。</p>
<p class="details" id="scope"></p></section>
</div><footer>这些用例特意覆盖读写边界。读数吻合只能说明本次所查位置与输入符合预期，无法直接估计全项目精确率或污点检出率。</footer></main>
<script type="application/json" id="data">@@DATA@@</script>
<script>
const byId=k=>document.getElementById(k), {stats,groups}=JSON.parse(byId('data').textContent)
const group=byId('group'), sample=byId('sample'), code=byId('code'), readings=byId('readings')
function append(parent,tag,text,cls=''){const e=document.createElement(tag);e.className=cls;e.textContent=text;parent.append(e);return e}
for(const [text,s,old] of [['原版读数吻合',stats.paired,true],['修复后读数吻合',stats.paired,false],['应改变且读对的写回',stats.slots.changed,false]]){
 const div=append(byId('stats'),'div','')
 append(div,'small',text)
 append(div,'strong',(old?s.previous.exact:s.auto.exact)+' / '+s.points)
}
for(const [k,g] of Object.entries(groups))group.add(new Option(g.title,k))
function show(key,selected){
 group.value=key;sample.replaceChildren()
 for(const name of Object.keys(groups[key].cases))sample.add(new Option(name,name))
 if(selected)sample.value=selected
 render()
}
function render(){
 const k=group.value,title=groups[k].title, {source,points}=groups[k].cases[sample.value]
 byId('title').textContent=title+' · '+(points[0].lang==='cpp'?'C++':'C')
 byId('stage').textContent=points[0].stage==='complete'?'该程序分析完成':'该程序仍有转换诊断'
 code.replaceChildren();readings.replaceChildren()
 source.forEach((line,i)=>{const span=append(code,'span','');append(span,'i',String(i+1).padStart(2,' ')+'  ');span.append(line)})
 function select(i){
  const p=points[i]
  Array.from(code.children).forEach((s,n)=>s.classList.toggle('selected',n+1===+p.line))
  Array.from(readings.children).forEach((s,n)=>s.classList.toggle('picked',n===i))
  const current=p.result==='exact'&&p.offResult==='exact'?'两种方式都与实测一致。':'请核查两种提取方式的结果。'
  let text='第 '+p.line+' 行读取 '+p.expression+'。'
  if(p.category==='changed')text+='实际从 '+p.before+' 变到 '+p.expected+'。'
  if(p.category==='unchanged')text+='这次调用应保留原值 '+p.before+'。'
  if(p.oldResult==='wrong')text+='原版读到 '+p.old+'。'
  if(p.oldResult==='unknown')text+='原版无法确定这个值。'
  byId('note').textContent=text+current
 }
 points.forEach((p,i)=>{
   const tr=append(readings,'tr','')
   const btn=append(append(tr,'td',''),'button',p.expression)
   btn.onclick=()=>select(i)
   for(const [key,state] of [['before'],['expected'],['old','oldResult'],['auto','result'],['off','offResult']]){
     const val=p[key]==='unknown'?'未知':(p[key]||'—')
     append(tr,'td',val,!state||!p[state]?'':p[state]==='exact'?(key==='old'?'':'new'):'old')
   }
 })
 const label=k==='jolt'?'原版参数检查未通过，Jolt 的 6 处读数仅计入修复后。':k==='extra'?'补充样例为本轮新建，没有修复前分数。':
 k==='controls'?'原有最小对照用于隔离单个语言行为。':'这里调用真实库里的函数，程序只执行选定的输入。'
 byId('scope').textContent=label+' 这一组共 '+stats[k].programs+' 个程序、'+stats[k].points+' 处读数。'
 const idx=points.findIndex(p=>p.category==='changed')
 select(idx<0?0:idx)
}
group.onchange=()=>show(group.value);sample.onchange=render
byId('demo1').onclick=()=>show('hdf5','inc2')
byId('demo2').onclick=()=>show('assimp','component1')
byId('demo3').onclick=()=>show('libxmp','inside')
function fromHash(){
 const [name,item]=location.hash.slice(1).split('/')
 if(Object.hasOwn(groups,name)&&Object.hasOwn(groups[name].cases,item))show(name,item)
 else show('hdf5','inc2')
}
window.addEventListener('hashchange',fromHash)
fromHash()
</script></html>
'''


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--directory',type=Path,default=DEST.parent)
    p.add_argument('--write',action='store_true')
    args=p.parse_args()
    path=args.directory/'readings.html'
    page=render(args.directory)
    if args.write:
        path.write_text(page)
    else:
        assert path.read_text()==page
