import json,sys,os,collections,re
from pathlib import Path
D=Path(os.environ['D']).resolve()
def walk(t):
 if isinstance(t,dict):
  if 'type' in t: yield t
  for k,v in t.items():
   if k not in ('_meta','loc','parent'): yield from walk(v)
 elif isinstance(t,list):
  for e in t:yield from walk(e)
def trees(r,p,fil=None):
 d=D/r/p
 for row in json.loads((d/'manifest.json').read_text())['results']:
  if fil is None or row['sourceFile'].endswith(fil):
   if row['output']: yield row,json.loads((d/row['output']).read_text())
def pos(n):
 l=n.get('_meta',{}).get('originalLocation',{})
 return l.get('sourcefile',''),l.get('start',{}).get('line',0)
def desc(n):
 if isinstance(n,list): return '['+','.join(desc(x) for x in n)+']'
 if not isinstance(n,dict):return str(n)
 return {'Identifier':n.get('name'),'Literal':str(n.get('value'))}.get(n.get('type')) or n.get('type','?')+'(' +','.join(str(k)+':'+desc(v) for k,v in n.items() if k in ['name','id','key','object','property','operator','callee','parameters','arguments','left','right','argument','expression','value','init','target','alternate','computed','test'])+')'
