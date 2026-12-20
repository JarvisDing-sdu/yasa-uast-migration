"""Render a self-contained, local Chinese reading guide. No web assets or network calls."""
from pathlib import Path
import json

names={'raster':'Leptonica · 四字节读写','qualifiers':'只读指针 · 别名与边界','glib':'GLib · GArray 下标',
       'aliases':'整数别名 · 加减与下标','vision':'OpenCV · 行跨度与元素','suite':'数组定位与 OpenEXR',
       'limits':'读回与边界','fields':'结构体字段与指针','bounds':'整数转换与求值顺序'}


def render(rows,cases):
    data=[]
    for g in names:
        for name in sorted(cases):
            item=cases[name]
            if item['group']!=g:continue
            selected=[r for r in rows if r['name']==name]
            assert len(selected)==6
            keys=['index','line','initial','expected','r9','r10','r11','r12','r13']
            readings=[{k:r[k] for k in keys if k in r} for r in selected]
            versions=[v for v in ['r9','r10','r11','r12'] if v in readings[0]]
            counts={v:selected[0][v+'_diagnostics'] for v in versions+['r13']}
            data.append(dict(name=name,code=item['code'].strip(),group=g,rows=readings,versions=versions,
                             language=item['language'],diagnostics=counts,other=selected[0]['system_initializers']))
    assert len(data)==len(cases)
    value=json.dumps(dict(groups=names,cases=data),ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    return Path(__file__).with_name('viewer.html').read_text().replace('<!--OBSERVATIONS-->',value)
