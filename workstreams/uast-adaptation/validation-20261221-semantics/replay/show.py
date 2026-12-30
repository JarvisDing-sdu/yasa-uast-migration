"""Render the local read-only HTML comparison. Uses the same evidence as score.py."""
import argparse
import json

from protocol import GROUPS, MID, PREVIOUS, ROOT, obj, open_archive
from score import measured, paired
from post import EXTRA, check


def cases(bank,groups=GROUPS):
    for group in groups:
        inputs=bank/'inputs'/group
        plan=obj(inputs/'plan.json')
        start='checkpoint' if group in EXTRA else 'before'
        if group=='renaming':
            latest=obj(bank/'final'/group/'auto.json')
            versions={'peer':{n:latest[n.replace('same','distinct') if 'same' in n else n.replace('distinct','same')]
                              for n in latest},'final':latest}
        else:
            versions={stage:obj(bank/stage/group/'auto.json') for stage in (start,'final')}
        if group in MID:
            for mode in obj(bank/'middle'/group/'run.json')['modes']:
                versions[mode]=obj(bank/'middle'/group/(mode+'.json'))
        for name,item in plan['cases'].items():
            source=(inputs/name/('main.'+item['lang'])).read_text().strip()
            stages=[stage for stage,rows in versions.items() if name in rows]
            points=[]
            for i,(line,values) in enumerate(item['expected']):
                expr=source.splitlines()[line-1].split('observe_integer(')[1].rsplit(', __LINE__',1)[0]
                measured={s:versions[s][name]['actual'][i][1] for s in stages}
                points.append(dict(line=line,label=expr,reference=values,**measured))
            yield dict(name=name,group=group,lang=item['lang'],source=source,points=points,
                       inputs=item['runs'],versions=[s for s in stages if s!='final'])


def render():
    bank=open_archive(ROOT/'evidence/paired.tar.xz')
    data,_=paired(bank)
    programs=list(cases(bank))
    assert len(programs)==data['total']['programs']==145
    assert sum(len(p['points']) for p in programs)==data['total']['sites']==487
    extra=open_archive(ROOT/'evidence/combinations.tar.xz')
    check(extra,measured)
    programs.extend(cases(extra,EXTRA))
    assert len({p['name'] for p in programs})==len(programs)==223
    assert sum(len(p['points']) for p in programs)==751
    del bank, extra
    # These are separate Engine runs on fixed-input sources. Never derive a
    # prediction by selecting from the original program's union or its oracle.
    import fixed_inputs
    from protocol import previous
    bank=open_archive(ROOT/'evidence/fixed-inputs.tar.xz')
    plan=previous.native_programs(bank/'inputs/fixed_inputs', fixed_inputs)
    checked=measured(bank,'fixed_inputs',plan,'final')
    used=set()
    for p in programs:
        if len(p['inputs'])==1:
            continue
        p['fixed']=[]
        for i,values in enumerate(p['inputs'],1):
            key=f"{p['name']}-arg{i}"
            assert plan['cases'][key]['runs']==[values]
            ref=plan['cases'][key]['expected']
            assert ref==[[r['line'],[v]] for r,v in zip(p['points'],values,strict=True)]
            row={}
            for mode in ('auto','off'):
                items=checked[mode,key][0]['actual']
                assert [n for n,_ in items]==[r['line'] for r in p['points']]
                row[mode]=[v for _,v in items]
            p['fixed'].append(row)
            used.add(key)
    assert used==set(plan['cases']) and len(used)==190
    base=(PREVIOUS.parent/'validation-20261221/replay/viewer.html').read_text()
    head=base.split('<title>')[0]+'<title>哪些语句真的执行了？ · YASA</title>\n'
    style='<style>'+base.split('<style>')[1].split('</style>')[0]
    payload=json.dumps(programs,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    return head+style+BODY.replace('/*CASES*/',payload)


BODY=r"""
@media(min-width:931px){.filters{grid-template-columns:1fr 1.4fr 1fr .85fr}}
td:first-child{font:13px monospace;white-space:normal;overflow-wrap:anywhere}
td:not(:first-child){font-size:14px}
caption{text-align:left;font-size:13px;margin:0 0 10px;color:var(--muted)}
h2{font-size:21px;margin:8px 0 10px}
#explain{margin-top:20px}
#explain strong{display:block;margin-bottom:4px}
#explain p{line-height:1.75}
#separate{margin-top:16px}
#separate summary{color:var(--teal);cursor:pointer;font-weight:700;line-height:1.5}
#separate p{font-size:13px;color:var(--muted);margin:8px 0}
#separate td.issue{color:var(--red)}
footer p{max-width:970px}
@media(max-width:530px){th,td,td:not(:first-child),td:first-child{font-size:12px;padding:7px 3px}
th,td{white-space:normal;overflow-wrap:anywhere}table{table-layout:fixed}td:first-child{width:23%}
h2{font-size:18px}.filters{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}}
</style></head>
<body>
<header><div><strong>YASA　/　C &amp; C++</strong><small>2026.12.21　·　表达式求值与对象生命周期</small></div>
<div><a href="readings.csv" download>下载逐行数据</a><a href="README.md">实验记录</a></div></header>
<div class="intro"><h1>哪些语句真的执行了？</h1>
<p>首批 145 个程序，读数吻合的位置从 262 处增至 487 处。另有 54 个后续程序和 12 对改名测试，单独对照。</p></div>
<div class="shortcuts" aria-label="常用案例">
<button class="shortcut" data-id="local-and-0-c">短路求值</button>
<button class="shortcut" data-id="leave-inner-3">两次析构</button>
<button class="shortcut" data-id="field-same-c">同名字段</button>
<button class="shortcut" data-id="nested-exit-1-same">只改字段名</button>
<button class="shortcut" data-id="nested-left-c">嵌套分支</button>
<button class="shortcut" data-id="joint-complement-cpp">两个条件共用输入</button>
<button class="shortcut" data-id="index-1-cpp" data-stage="auto">数组下标自增</button>
<button class="shortcut" data-id="width-byte-0-cpp">256 转成零</button>
<button class="shortcut" data-id="forward-ref">模板返回引用</button>
<button class="shortcut" data-id="guard-ptr">析构写回</button>
<button class="shortcut" data-id="recast-timer-false" data-stage="off">Recast 关闭计时</button>
<button class="shortcut" data-id="cross-256-c">GLib 宏</button>
</div>
<div class="filters">
<label>分组<select id="group"></select></label>
<label>源程序<select id="program"></select></label>
<label>对照版本<select id="version"></select></label>
<label>查看一次运行<select id="input"></select></label></div>
<main><section class="source"><div class="run"><span class="kicker" id="lang"></span><small>原始行号</small></div>
<h2 id="title"></h2><pre id="code"></pre>
<p>黄色行表示对照版本的候选集合与实测有差异。observe_integer 读取表达式的值和源码行号。</p></section>
<section aria-live="polite"><div class="run"><span class="kicker">逐行对照</span><span class="count" id="count"></span></div>
<h2 id="finding"></h2><div class="scroll"><table><caption>切换输入可查看单次运行值。评分使用全部给定输入的取值集合。</caption>
<thead><tr><th>位置</th><th id="argc"></th><th>实测集合</th><th id="stage"></th><th id="last"></th></tr></thead>
<tbody id="rows"></tbody></table></div>
<details id="separate" hidden open>
<summary id="fixedTitle"></summary>
<p>将 main 的参数换成局部变量 <code id="init"></code>，保留原计算和行号。下表对同一个固定输入重新编译、运行和分析。<a href="input-checks.csv" download>下载明细</a></p>
<div class="scroll"><table>
<thead><tr><th>位置</th><th>实测</th><th>原生提取</th><th>命令行提取</th></tr></thead>
<tbody id="specific"></tbody></table></div>
</details>
<div class="note" id="explain"><strong id="question"></strong><p id="reason"></p></div>
<p class="caption" id="caption"></p>
</section></main>
<footer><p>每行单独评分，未知也记为不一致。两个位置分别算对，仍不能证明它们的值能同时出现。可选“两个条件共用输入”，看第三个表达式如何检验这一点。本组包含开发期间用于复现错误的程序。</p></footer>
<script>
'use strict';
const programs=/*CASES*/;
const $=id=>document.getElementById(id);
const stages={before:'修复前',checkpoint:'首次定版',peer:'另一写法',auto:'中间版 · 原生',off:'中间版 · 命令行'};
const groups={sequencing:'短路与副作用',gates:'条件读写',nested:'嵌套分支',pairs:'关联取值',lifetimes:'对象与引用',
ownership:'对象与成员',conversions:'多个类型转换',widths:'整数位宽',transfer_check:'真实头文件',
combinations:'组合复核',bindings:'变量与字段',renaming:'改名对照'};
const labels={c:'C',cpp:'C++'};
const why={
  combinations:['多个操作叠加后还能得到正确结果吗？','这批程序在第一次固定代码后新增。比较短路、自增、指针读写、条件组合与离开作用域的实际结果。'],
  bindings:['初始化式里的名字指向谁？','给字段与外部变量取相同或不同的名称，再检查两个位置。两者的存储和读写都应当独立。'],
  renaming:['只改字段名会改变读数吗？','最后一版固定后，给同一段程序换一个字段名。两份源码应产生一致的结果。两列都使用最终版本。'],
  'field-same-c':['p.copy 应该是 11 还是 17？','初始化 p 时，x 仍指外部变量。字段 p.x 先收到 11，p.copy 再收到 17。最后把外部 x 改为 23 不会改变已拷贝的两个字段。'],
  'leave-inner-3':['为什么先是 18，再是 183？','内层 b 先析构，1 × 10 + 8 得到 18。外层 a 后析构，18 × 10 + 3 得到 183。首次定版把外部变量和指针字段混在一起。切换到中间版，能看到只修名字之后的未知值。'],
  sequencing:['右侧有机会执行吗？','先判断左侧，再决定是否执行右侧。对比 n 和 out，注意两者都可能被改写。'],
  gates:['表达式改动了哪些位置？','分别看返回值、写入目标和未触及的值。C++ 重载的运算符还要检查调用时实际传入的参数。'],
  nested:['内层写入在哪条路径上发生？','内层退出时只合并自己的分支。外层另一条路径仍需从进入时的值开始。'],
  pairs:['x 和 y 能同时取哪些值？','十位来自 x，个位来自 y。检查 pair 可以排除两个条件不可能同时产生的组合。'],
  lifetimes:['修改落在原对象上了吗？','观察引用、拷贝和作用域结束时发生的写入。对照不同对象在调用前后的值。'],
  ownership:['哪个对象持有这个成员？','检查实际接收者、被修改的成员以及对象离开作用域后的值。'],
  conversions:['先后转换会互相干扰吗？','同一作用域的两个转换结果应彼此独立。对照源变量和转换后的值。'],
  widths:['条件使用的是转换后的值吗？','先按目标位宽换算，再判断真假。字面量和存进变量的相同数值应得到一致的结果。'],
  transfer_check:['值越过字节边界后怎样变化？','先转成无符号字节，再用真实头文件里的宏或模板把数值限制在 3 到 9。最后检查短路是否阻止写入。'],
  'local-and-0-c':['n 为什么仍是 2？','flag 为 0，内置 && 跳过右侧的 n += 3。因此 n 保持 2，三元表达式只能取 29。'],
  'index-1-cpp':['下标增加了几次？','i++ 应只执行一次。写入 a[0] 后它变为 6，i 为 1，整个条件为真。'],
  'nested-left-c':['为何会有三个值？','切换 argc 为 1、2、3。n 从 7 出发，分别加 3、减 1、加 4，结果只可能是 10、6、11。'],
  'joint-complement-cpp':['为什么 11 和 22 不可能出现？','两个判断使用同一份 argc。它小于 3 时只能有 10 + 2，否则只能有 20 + 1。切换输入看 pair 的变化。'],
  'guard-ptr':['离开花括号后发生了什么？','Guard 持有指向 n 的指针。析构函数在作用域结束时给 n 加 5，于是作用域内读到 7，外面读到 12。'],
  'recast-timer-false':['关闭计时后不应发生写入','中间版的命令行提取仍触发两次更新。修复后保留初值 2 和 5。切换到同组的 recast-timer-true，就能看到真正启用计时时的 5 和 12。'],
  'forward-ref':['x 为什么能改变 n？','模板实例返回 int&，x 又以引用接收。给 x 加 3 后，n 也应变为 5。可比较同组的 forward-copy。'],
  'width-byte-0-cpp':['256 为什么会变为 0？','实测环境的 unsigned char 有 8 位，256 转换后为 0。右侧不执行，n 保留 7。']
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
  $('finding').textContent=stage==='peer'?'两种写法逐行对照':bad.length?'修正了 '+bad.length+' 处读数':'两版读数均与实测吻合';
  $('last').textContent=stage==='peer'?'当前写法':'修复后';
  const alt=p.name.includes('same')?p.name.replace('same','distinct'):p.name.replace('distinct','same');
  $('caption').textContent=stage==='peer'?'另一个程序为 '+alt+'。只改变字段名。':
    '参考值来自 Clang 和 GCC 编译执行的程序。'+(p.versions[0]==='checkpoint'?'这批用首次定版作对照。':'这批用上轮分支实验结束时的版本作对照。')+'两种提取方式在最终版的读数相同。';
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
  $('separate').hidden=!p.fixed;
  $('specific').replaceChildren();
  if(p.fixed){
    const fixed=p.fixed[index];
    let matches=0;
    $('init').textContent='int argc = '+(index+1);
    for(const [i,r] of p.points.entries()){
      const tr=document.createElement('tr');
      const v=String(p.inputs[index][i]),a=format(fixed.auto[i]),b=format(fixed.off[i]);
      if(v===a&&v===b)matches++;
      [r.line+' · '+r.label,v,a,b].forEach((value,j)=>{
        const td=document.createElement('td');td.textContent=value;
        if(j>1&&value!==v)td.className='issue';
        tr.append(td);
      });
      $('specific').append(tr);
    }
    $('fixedTitle').textContent='固定 argc = '+(index+1)+' 再算一次　'+matches+' / '+p.points.length+' 处吻合';
  }
  const [q,reason]=why[p.name]||why[p.group];
  $('question').textContent=q;
  $('reason').textContent=reason;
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
options('group',[['all','全部 223 个程序'],...Object.entries(groups)],'all');
$('group').onchange=()=>select($('group').value);
$('program').onchange=()=>configure();
$('input').onchange=$('version').onchange=draw;
for(const b of document.querySelectorAll('[data-id]'))b.onclick=()=>select('all',b.dataset.id,b.dataset.stage);
function openLinkedExample(){
  const id=location.hash.slice(1);
  select('all',programs.some(p=>p.name===id)?id:'local-and-0-c');
}
window.addEventListener('hashchange',openLinkedExample);
openLinkedExample();
</script></body></html>
"""


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled')
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write', action='store_true')
    html=render()
    path=ROOT/'readings.html'
    if cli.parse_args().write:
        path.write_text(html)
    else:
        assert path.read_text()==html
    print(path.name,'223 cases / 751 readings')
