"""Render a portable, read-only per-statement comparison from the paired archive."""
import json
from freeze import HERE, obj
from bundle import open_archive


def cases(bank):
    seen=set()
    for group in ('first','writes','guards','thresholds','transfer','variation','resample'):
        plan=obj(bank/'inputs'/group/'plan.json')
        stages=['before','final']
        if group=='variation':stages.insert(1,'second')
        if group=='transfer':stages.insert(1,'initial')
        versions={s:obj(bank/s/group/'auto.json') for s in stages}
        for name,item in plan['cases'].items():
            if group=='guards' and name.startswith('unrelated-'):
                continue
            assert name not in seen
            seen.add(name)
            program=(bank/'inputs'/group/name/('main.'+item['lang'])).read_text().strip()
            lines=program.splitlines()
            points=[dict(line=n,label=lines[n-1].split('observe_integer(')[1].split(', __LINE__')[0],
                         reference=values,**{s:versions[s][name]['actual'][i][1] for s in stages})
                    for i,(n,values) in enumerate(item['expected'])]
            yield dict(name=name,group=group,lang=item['lang'],source=program,points=points,
                       inputs=item['runs'],versions=stages[:-1])


def render():
    data=list(cases(open_archive(HERE.parent/'evidence/paired.tar.xz')))
    assert len(data)==106 and sum(len(c['points']) for c in data)==568
    old=(HERE.parents[1]/'validation-20261221/replay/viewer.html').read_text()
    head=old.split('<title>')[0]+'<title>条件变化后，数组能读到哪些值？ · YASA</title>\n'
    css='<style>'+old.split('<style>')[1].split('</style>')[0]
    return head+css+body.replace('/*CASES*/',json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c'))


body=r"""
@media(min-width:931px){.filters{grid-template-columns:1.05fr 1.4fr .95fr .85fr}}
td:first-child{font:13px monospace;white-space:normal;overflow-wrap:anywhere}
td:not(:first-child){font-size:14px}
pre{white-space:pre-wrap;overflow-wrap:anywhere}
caption{text-align:left;font-size:13px;margin:4px 0 9px;color:var(--muted)}
h2{font-size:21px;margin:8px 0 6px}
</style></head>
<body>
<header><div><strong>YASA　/　C &amp; C++</strong><small>2026.12.21　·　分支与数组读写</small></div>
<div><a href="readings.csv" download>下载逐行数据</a><a href="README.md">实验记录</a></div></header>
<div class="intro"><h1>条件变化后，数组能读到哪些值？</h1>
<p>106 个程序，568 个观测位置。与实际运行的取值集合完全吻合的，从 314 处增加到 568 处。</p></div>
<div class="shortcuts" aria-label="常用案例">
<button class="shortcut" data-id="variation-0-c" data-stage="second">连续两次写入</button>
<button class="shortcut" data-id="unrelated-cpp">补齐边界输入</button>
<button class="shortcut" data-id="bounds-in-c">确定的下标</button>
<button class="shortcut" data-id="opus-4" data-stage="initial">Opus 嵌套宏</button>
<button class="shortcut" data-id="imath-4">Imath 模板</button>
<button class="shortcut" data-id="resample-1-cpp">换种子复测</button></div>
<div class="filters">
<label>分组<select id="group"></select></label>
<label>源程序<select id="program"></select></label>
<label>对照版本<select id="version"></select></label>
<label>查看一次运行<select id="input"></select></label></div>
<main><section class="source"><div class="run"><span class="kicker" id="lang"></span><small>原始行号</small></div>
<h2 id="title"></h2><pre id="code"></pre>
<p>黄色行表示对照版本的候选集合和实测有差异。observe_integer 记录指定表达式的值和源码行号。</p></section>
<section aria-live="polite"><div class="run"><span class="kicker">逐行对照</span><span class="count" id="count"></span></div>
<h2 id="finding"></h2><div class="scroll"><table><caption>切换输入可查看单次执行。评分始终使用全部输入的取值集合。</caption>
<thead><tr><th>读取位置</th><th id="argc"></th><th>实测集合</th><th id="stage"></th><th>修复后</th></tr></thead>
<tbody id="rows"></tbody></table></div>
<div class="note" id="explain"></div><p class="caption">Clang 的两种提取方式均已实测，逐行结果相同。参考值来自 Clang 和 GCC 编译后运行的程序。</p>
</section></main>
<footer><p>范围限于这批输入和读数。多个位置分别算对，仍不足以推断它们能在同一次运行中同时出现。两组随机样例共用一个生成器。</p></footer>
<script>
'use strict';
const programs=/*CASES*/;
const $=id=>document.getElementById(id);
const stages={before:'原版',initial:'第一轮',second:'第二轮',final:'修复后'};
const groups={first:'条件和边界',writes:'数组写入',guards:'相互关联的条件',thresholds:'不同阈值',transfer:'真实头文件',variation:'生成样例',resample:'换种子复测'};
const labels={c:'C',cpp:'C++'};
const explanation={
  first:'对照确定输入和多值输入。只有所有可能值都支持同一个判断，才选择单边。',
  writes:'数组只改了一个位置。下标不确定时，每个可能被写到的位置仍可能保留原值。',
  guards:'两处条件读取的参数是否相同、是否在中途被修改，决定了能否共用一次判断。',
  thresholds:'切换 argc，检查阈值上、小于阈值和大于阈值时，读数分别怎么变。',
  transfer:'程序直接包含了库的真实头文件。检查范围限于这里调用的宏或函数。',
  variation:'第一次写入保证 a[i] 已更新。第二次写入若选中同一格，a[i] 读到第二个值，否则读到第一个值。',
  resample:'代码固定后更换种子，重新选择数组大小、比较条件、位置和写入值。'
};
const format=v=>v===null?'未知':v.length===1?String(v[0]):'{'+v.join(', ')+'}';
const pick=()=>programs.find(c=>c.name===$('program').value);
function options(id,values,preferred){
  const node=$(id);
  node.replaceChildren(...values.map(([key,title])=>new Option(title,key)));
  if(values.some(([key])=>key===preferred))node.value=preferred;
}
function draw(){
  const p=pick(),stage=$('version').value,index=Number($('input').value);
  const bad=p.points.filter(r=>format(r[stage])!==format(r.reference));
  const good=p.points.filter(r=>format(r.final)===format(r.reference)).length;
  const focus=new Set(bad.map(r=>r.line));
  $('lang').textContent=labels[p.lang]+'　/　'+groups[p.group];
  $('title').textContent=p.name;
  $('count').textContent=(p.points.length-bad.length)+' / '+p.points.length+'  →  '+good+' / '+p.points.length;
  $('finding').textContent=bad.length?'修正了 '+bad.length+' 处读数':'两版读数均与实测吻合';
  $('argc').textContent=p.inputs.length===1?'实测值':'argc = '+(index+1);
  $('stage').textContent=stages[stage];
  $('code').replaceChildren(...p.source.split('\n').map((line,i)=>{
    const s=document.createElement('span'), n=document.createElement('i');
    n.textContent=i+1;s.className=focus.has(i+1)?'mark':line.includes('observe_integer')?'obs':'key';
    s.append(n,document.createTextNode(line));return s;
  }));
  $('rows').replaceChildren(...p.points.map((r,i)=>{
    const tr=document.createElement('tr');
    [r.line+' · '+r.label, p.inputs[index][i],format(r.reference),format(r[stage]),format(r.final)].forEach((v,j)=>{
      const td=document.createElement('td');td.textContent=v;
      if(focus.has(r.line))td.className=j===3?'issue':j===4?'hit':'';
      tr.append(td);
    }); return tr;
  }));
  $('explain').textContent=p.name.startsWith('unrelated-')?
    '第一批只跑了 argc = 1、2。改成 5 再看 a[3]，可以观察到之前漏掉的 42。原输入和补测记录均已保留。':
    p.name.startsWith('opus-')?'先取较大值，再取较小值。第一轮算对了内层表达式，外层比较仍保留了多余分支。':explanation[p.group];
  for(const b of document.querySelectorAll('[data-id]'))b.setAttribute('aria-pressed',String(b.dataset.id===p.name));
}
function configure(stage){
  const p=pick();
  options('version',p.versions.map(v=>[v,stages[v]]),stage);
  options('input',p.inputs.map((_,i)=>[String(i),p.inputs.length===1?'固定输入':'argc = '+(i+1)]),'0');
  draw();
}
function select(group,name,stage){
  $('group').value=group;
  options('program',programs.filter(c=>group==='all'||c.group===group).map(c=>[c.name,labels[c.lang]+' · '+c.name]),name);
  configure(stage);
}
options('group',[['all','全部 106 个程序'],...Object.entries(groups)],'all');
$('group').onchange=()=>select($('group').value);
$('program').onchange=()=>configure();
$('input').onchange=$('version').onchange=draw;
for(const b of document.querySelectorAll('[data-id]'))b.onclick=()=>select('all',b.dataset.id,b.dataset.stage);
select('all','variation-0-c','second');
</script></body></html>
"""


if __name__=='__main__':
    (HERE.parent/'readings.html').write_text(render())
