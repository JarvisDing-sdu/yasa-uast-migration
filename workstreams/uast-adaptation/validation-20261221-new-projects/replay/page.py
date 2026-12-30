"""Generate a stand-alone, offline project and value comparison page from the verified tables."""
from pathlib import Path
from html import escape
from collections import Counter
import csv,json
from results import ORDER,TITLES,DEST

SAMPLE_LABELS={
'libxmp':dict(inside='位置 1',end='位置 3',before='位置 −1'),
'sndfile':{kind+str(n):('无符号' if kind=='unsigned' else '有符号')+f'，写 {n} 项' for kind in ('unsigned','signed') for n in (0,1,2)},
'hdf5':{k+str(n):('递增' if k=='inc' else '连乘')+f'，长度 {n}' for k in ('inc','product') for n in (0,1,2)},
'openal':dict(below='低于下界',inside='界内',above='高于上界',reversed='交换上下界'),
'assimp':dict(component1='写入绿色分量',component3='写入透明度分量'),
'jolt':dict(negative='输入 −3',zero='输入 0',positive='输入 4')}
STATUS={'exact':'吻合','wrong':'数值不符','unknown':'无法确定'}


def page():
    s=json.loads((DEST/'summary.json').read_bytes())
    bodies=json.loads((DEST/'headers.json').read_bytes())
    assert bodies['measurements']==s['archive']
    header_rows=[]
    for n,h in bodies['projects'].items():
        r=h['lines']
        counts=[r['distinct'],r['always'],r['sometimes'],r['never']]
        assert counts[0]==sum(counts[1:])
        ratio=r['found']/r['expected']
        cells=''.join(f'<td>{x:,}</td>' for x in counts)
        label=f"{r['found']:,} / {r['expected']:,}"
        style='wrong' if r['missed'] else 'exact'
        header_rows.append(f'<tr><th scope="row">{TITLES[n]}</th><td>{label}</td><td class="{style}">{ratio:.2%}</td>{cells}</tr>')
    assert bodies['projects']['assimp']['lines']['missed']==54784
    values=list(csv.DictReader((DEST/'values.csv').read_text().splitlines()))
    project_rows=[]
    for n in ORDER:
        p=s['projects'][n]
        cells=[p['selected'],p['exported'],p['clean'],p['partial'],p['failed']]
        fact=f"{p['found']:,} / {p['reference']:,}" if p['reference'] else '未导出'
        project_rows.append('<tr><th scope="row">'+TITLES[n]+'</th>'+''.join(f'<td>{x:,}</td>' for x in cells)+f'<td>{fact}</td></tr>')
    p=s['total']
    assert (p['exported'],p['selected'],p['clean'],p['found'],p['reference'])==(940,1078,637,123452,123455)
    assert p['values']=={'exact':31,'wrong':6,'unknown':27}
    slots=[r for r in values if r['slot']=='changed' and r['run']=='base']
    assert len(slots)==12 and Counter(r['status'] for r in slots)=={'unknown':6,'wrong':6}
    detail=[]
    for r in values:
        if r['run']!='base':continue
        n=r['project']
        case=SAMPLE_LABELS[n][r['case']]
        current=r['observed'] if r['observed']!='unknown' else '？'
        before=r['before'] or '—'
        tag=r['status']
        display=STATUS[tag]
        detail.append(f"""<tr data-p="{n}" data-s="{tag}" data-slot="{r['slot']}"><th scope="row">{TITLES[n]}</th>
<td>{case}</td><td><code>{escape(r['expression'])}</code></td><td>{before}</td><td>{r['expected']}</td>
<td>{current}</td><td class="{tag}">{display}</td></tr>""")
    cases=''.join(f'<option value="{name}">{TITLES[name]}</option>' for name in ORDER if name!='jolt')
    return (TEMPLATE.replace('%ROWS%','\n'.join(project_rows)).replace('%SAMPLES%','\n'.join(detail))
            .replace('%OPTIONS%',cases).replace('%HEADERS%','\n'.join(header_rows)))


TEMPLATE="""<!doctype html>
<html lang="zh-CN">
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>YASA · 六个新项目的 UAST 与写回验证</title>
<style>
:root{--ink:#162f3c;--sub:#48616c;--teal:#02695c;--orange:#953a21;--line:#cddbdd;--soft:#e9f2f1;--white:#fff}
*{box-sizing:border-box}body{margin:0;color:var(--ink);font:16px/1.63 system-ui,"Noto Sans CJK SC","Microsoft YaHei",sans-serif;background:#f2f5f5}
main{max-width:1040px;margin:28px auto 64px;padding:38px 52px 46px;background:white;border-top:5px solid var(--teal)}
.kicker{font-weight:700;color:var(--teal);font-size:14px;letter-spacing:.065em;display:flex;justify-content:space-between;gap:1rem;flex-wrap:wrap}
h1{font-size:clamp(27px,4vw,39px);line-height:1.27;margin:15px 0}h2{font-size:24px;line-height:1.3;margin:0 0 12px}h3{margin:2px 0 8px;font-size:18px}
p{margin:8px 0 16px;color:var(--sub)} strong{color:var(--ink)}a{color:var(--teal);text-underline-offset:3px}nav{display:flex;flex-wrap:wrap;gap:18px;font-size:15px}
.strip,.examples{display:grid;gap:14px;grid-template-columns:1fr 1fr 1fr;margin:22px 0}.strip>div{padding:12px 16px;background:var(--soft);border-top:2px solid #549186}
.strip b{display:block;font-size:28px;line-height:1.36;font-variant-numeric:tabular-nums}.strip span{font-size:14px;color:var(--sub)}.strip>div:last-child{background:#fff2eb;border-color:#b65736}
section{padding-top:30px;margin-top:28px;border-top:1px solid var(--line)}.scroll{overflow:auto}table{border-collapse:collapse;white-space:nowrap;width:100%;font-size:15px;font-variant-numeric:tabular-nums}
td,th{padding:8px 11px;text-align:right;border-bottom:1px solid #dfe7e9}th:first-child{text-align:left}thead,tfoot{background:#e9f0f2;font-weight:650}
tbody tr:hover{background:#f3f8f8}.small{font-size:14px;line-height:1.7}.trial{padding:12px 16px;border-left:3px solid #537a97;background:#f0f5fa;color:var(--ink);margin-top:16px}
.examples{grid-template-columns:1fr 1fr}.examples article{border:1px solid var(--line);padding:15px 18px}.examples p{margin:7px 0;font-size:15px}
pre{overflow:auto;background:#eff5f6;padding:12px 14px;margin:10px 0}code,pre{font:14px/1.65 ui-monospace,"DejaVu Sans Mono",monospace}
.filters{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin:17px 0 8px}button,select{font:inherit;font-size:14px;line-height:1.5;color:var(--ink);border:1px solid #becfd3;background:white;border-radius:5px;padding:7px 12px;cursor:pointer}
button[aria-pressed=true]{background:var(--teal);color:white;border-color:var(--teal)}.filters label{font-size:14px;color:var(--sub)}
#t tbody td:nth-child(2),#t tbody td:nth-child(3),#t thead th:nth-child(2),#t thead th:nth-child(3){text-align:left}
.wrong{color:var(--orange);font-weight:650}.exact{color:var(--teal)}.unknown{color:#835819}
output{display:block;min-height:27px;color:var(--sub);font-size:14px;margin-bottom:10px}
[hidden]{display:none!important}.footer{font-size:14px;border-top:1px solid var(--line);padding-top:16px;margin-top:25px}
@media(max-width:760px){body{background:white}main{margin:0;padding:22px 16px}.strip,.examples{grid-template-columns:1fr;gap:9px}.strip>div{display:flex;align-items:baseline;gap:16px}.strip b{font-size:23px}.examples article{min-width:0}td,th{padding:7px 9px}h2{font-size:21px}.kicker{gap:5px}}
@media print{body{background:white}main{margin:0;max-width:none;padding:10px;font-size:12px}nav,.filters{display:none}.scroll{overflow:visible}table,pre,code,.small,.examples p{font-size:11px}.examples article, tr, .trial{break-inside:avoid}h2{break-after:avoid}td,th{padding:4px 6px}.strip b{font-size:20px}.strip span{font-size:11px}}
</style>
<main>
<div class="kicker"><span>YASA　/　C 与 C++ 前端验证</span><span>2026.12.21　·　Clang 23.1.8</span></div>
<h1>树里有赋值，调用方读到新值了吗？</h1>
<p>用六个开源库检查三件事。先核对是否导出，再对齐源码中的关键操作，最后把真实函数的运行结果与 Analyzer 的推算对照。</p>
<div class="strip">
<div><b>940 / 1,078</b><span>当前版本成功导出的编译单元</span></div>
<div><b>123,452 / 123,455</b><span>可在主文件中对齐的操作组</span></div>
<div><b>0 / 12</b><span>抽样中应改变且正确读回的位置</span></div>
</div>
<nav><a href="#projects">六个项目</a><a href="#headers">头文件覆盖</a><a href="#why">两个反例</a><a href="#readings">逐个查看 64 处读数</a></nav>
<section id="projects">
<h2>哪些项目可以直接导出？</h2>
<p>按实际编译语言统计，C 导出 620/620，C++ 导出 320/458。成功导出的树都能读取，根节点均为 <code>CompileUnit</code>，语法诊断均为零。</p>
<div class="scroll"><table>
<thead><tr><th>构建目标所属项目</th><th>应测</th><th>导出</th><th>无转换诊断</th><th>部分转换</th><th>失败</th><th>主文件操作组对齐</th></tr></thead>
<tbody>%ROWS%</tbody>
<tfoot><tr><th>合计</th><td>1,078</td><td>940</td><td>637</td><td>303</td><td>138</td><td>123,452 / 123,455</td></tr></tfoot>
</table></div>
<p class="small">选定库目标共 755,365 行主文件。Assimp 包含 4 个 C 单元。893 个已导出单元含可核对的操作，另 47 个没有符合条件的组。仅比较主文件中两端均非宏位置的函数定义、返回、赋值、自增自减和简单直接调用。同一单元内按行号、种类及名称或操作符合并。三组差异都在 OpenAL 的编译期断言中。</p>
<p class="trial"><strong>另做的 Jolt 对照</strong>　当前版本因编译参数检查而停止。临时副本允许将原有 4 个参数传给 Clang 后，导出 138/138，全部仍有转换诊断。平方和立方的 6 个读数均吻合。以上对照不计入当前版本。</p>
</section>
<section id="headers">
<h2>同一份头文件，每次都能导出吗？</h2>
<p>在 940 个已导出单元中，630 个包含可核对的头文件函数体。按单元分别对齐这些函数体的起始行和函数名。C 的结果为 <strong>4,629 / 4,629</strong>，C++ 为 <strong>64,558 / 119,342</strong>，所有缺失都集中在 Assimp。</p>
<div class="scroll"><table id="bodies">
<thead><tr><th>项目</th><th>每次出现都计数</th><th>对齐率</th><th>独立位置</th><th>总能找到</th><th>时有时无</th><th>始终缺失</th></tr></thead>
<tbody>%HEADERS%</tbody></table></div>
<p class="small">左边的比例包含重复引用。右边按物理文件和起始行去重。比如一个函数在 100 个单元中出现，只导出 90 次，左边记 90 / 100，右边记 1 个“时有时无”的位置。Jolt 在当前版本未导出，不参加本表。</p>
<p class="trial"><strong>Assimp 缺了多少？</strong>　204 个编译单元受影响。54,784 次缺失都被行映射标成系统头，去重后涉及 38 个项目头文件的 489 个位置。其中 455 个在其他单元里能找到。这项核对只确认函数体出现，函数内部行为还要单测。</p>
</section>
<section id="why">
<h2>为什么还不能按导出率验收？</h2>
<div class="examples"><article><h3>HDF5 · 零诊断，写回有误</h3>
<pre>while (n--)
    *v1++ += *v2++;</pre>
<p>当 n 为 2，两个数组的开头分别是 [7, 9] 和 [3, 5]。实测读到 <strong>[10, 14]</strong>，YASA 仍给出 <strong>[7, 9]</strong>。UAST 保留了循环条件、指针自增、解引用和复合赋值。</p>
</article><article><h3>Assimp · 头文件中的定义会消失</h3>
<pre>scene.h → types.h → color4.inl
                operator[] × 2</pre>
<p>Clang 在 203 个单元看到了同一对重载，YASA 仅在 36 个单元保留了两者。其余 167 个中有 4 个没有转换诊断。单独核对主文件无法发现此问题。</p>
</article></div>
<p class="small">另做 42 个最小对照检验指针、循环、字段、头文件。原生和命令行两种提取方式在这些对照里的静态读数一致。未用这些对照增加真实项目样本量。</p>
</section>
<section id="readings">
<h2>调用前、运行后和静态推算</h2>
<p>用五个能导出的项目构造 21 组固定输入。两个编译优化级别的运行结果一致。YASA 在 64 处读数中有 <strong>31 处吻合，6 处数值不符，27 处无法确定</strong>。抽样偏重读写和边界情况，不代表整库准确率。</p>
<div class="filters"><button data-group="changed" aria-pressed="true">应改变</button><button data-group="unchanged">应保持</button><button data-group="wrong">数值不符</button><button data-group="unknown">无法确定</button><button data-group="all">全部读数</button>
<label>项目　<select id="project"><option value="all">全部项目</option>%OPTIONS%</select></label></div>
<output id="count" aria-live="polite"></output>
<div class="scroll"><table id="t"><thead><tr><th>项目</th><th>输入</th><th>读数</th><th>调用前</th><th>运行后</th><th>YASA</th><th>结果</th></tr></thead><tbody>
%SAMPLES%
</tbody></table></div>
<p class="small">“？”表示未得到可核对的确定数值，“—”表示没有对应的调用前读数。12 个应改变的读数来自固定输入，可指向同一段代码的不同调用。另有 35 个应保持的读数和 17 个返回值等其他读数。</p>
</section>
<div class="footer">本轮只验证现有工作区。当前版本包括前次尚未提交的修改。可在同目录 <code>README.md</code> 和 <code>replay/</code> 中核对范围、复核方法及限制。</div>
</main>
<script>
const rows=Array.from(document.querySelectorAll('#t tbody tr'));
const buttons=Array.from(document.querySelectorAll('[data-group]'));
const project=document.querySelector('#project');
let group='changed';
function update(){
  buttons.forEach(b=>b.setAttribute('aria-pressed',b.dataset.group===group?'true':'false'));
  const selected=rows.filter(r=>{
    const match=(project.value==='all'||project.value===r.dataset.p) &&
      (group==='all'||group===r.dataset.slot||group===r.dataset.s);
    r.hidden=!match;return match;
  });
  const n=s=>selected.filter(r=>r.dataset.s===s).length;
  document.querySelector('#count').textContent=selected.length ?
    '显示 '+selected.length+' 处　·　吻合 '+n('exact')+'　·　数值不符 '+n('wrong')+'　·　无法确定 '+n('unknown') :
    '所选项目没有这类读数。选择“全部读数”查看其他类型。';
}
buttons.forEach(b=>b.addEventListener('click',()=>{group=b.dataset.group;update();}));
project.addEventListener('change',update);
update();
</script>
</html>
"""

if __name__=='__main__':
    (DEST/'readings.html').write_text(page())
