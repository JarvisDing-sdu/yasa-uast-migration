from look import *
if not __debug__: raise RuntimeError("Run without -O")
import shlex,subprocess,time
r=sys.argv[1]
tests={'leveldb':('util/coding.cc',['GetVarint32']),'re2':('re2/re2.cc',['FullMatchN','PartialMatchN']),'box2d':('src/dynamics/b2_world.cpp',['Step']),'libxml2':('xmlstring.c',['xmlStrQEqual']),'libgit2':('src/libgit2/libgit2.c',['git_libgit2_version'])}
def check(t,p):
 def kind(n,k): return [a for a in walk(n) if a.get('type')==k]
 def name(n):return n.get('name') or n.get('property',{}).get('name')
 def call(n,key):return [a for a in kind(n,'CallExpression') if name(a['callee'])==key]
 found=[]
 for fn in tests[p][1]:
  body,=[a['body'] for a in kind(t,'FunctionDefinition') if (a.get('id') or {}).get('name')==fn and pos(a)[0].endswith('/'+tests[p][0])]
  if p=='leveldb':
   a,=call(body,'GetVarint32Ptr')
   assert [name(s) for s in a['arguments']]==['p','limit','value']
   b,=call(body,'operator=')
   dest=b['callee']['object']
   assert dest['type']=='DereferenceExpression' and name(dest['argument'])=='input'
   assert [a['argument']['value'] for a in kind(body,'ReturnStatement')]==[False,True]
  if p=='re2':
   a,=kind(body,'ReturnStatement'); c,=call(body,'DoMatch')
   assert c is a['argument'] and name(c['callee']['object'])=='re'
   text,anchor,null,args,n=c['arguments']
   assert [name(e) for e in [text,args,n]]==['text','args','n']
   assert anchor['value']==(2 if fn=='FullMatchN' else 0) and null['value'] is None
  if p=='box2d':
   for meth in ['Solve','SolveTOI','ClearForces']:
    c,=call(body,meth)
    assert [name(e) for e in c['arguments']]==(['step'] if meth!='ClearForces' else [])
   assert [e['right']['value'] for e in kind(body,'AssignmentExpression') if name(e['left'])=='m_locked']==[True,False]
  if p=='libxml2':
   c,=call(body,'xmlStrEqual')
   assert [name(a) for a in c['arguments']]==['name','str'] and any(a['argument'] is c for a in kind(body,'ReturnStatement'))
   assert collections.Counter(name(a['argument']) for a in kind(body,'UnaryExpression') if a['operator']=='++' and a['isSuffix'])=={'name':1,'str':3,'pref':1}
  if p=='libgit2':
   assignments=kind(body,'AssignmentExpression')
   assert [(a['left']['type'],name(a['left']['argument']),a['right']['value']) for a in assignments]==[('DereferenceExpression',k,v) for k,v in zip(['major','minor','rev'],[1,9,1])]
   assert [e['argument']['value'] for e in kind(body,'ReturnStatement')]==[0]
  found.append(fn)
 return found
for p in sys.argv[2:] or list(tests):
 start=time.time()
 f,names=tests[p]; d=D/r/p; probe=d.parent/(p+'.probe.json'); db=D/(p+'-build/compile_commands.json')
 m=json.loads((d/'manifest.json').read_text())
 expected={a['file']:shlex.split(a['command']) for a in json.loads(db.read_text())}
 assert str(D/p/f) in expected
 assert len(expected)==m['total']==m['completed']==len(m['results'])
 assert set(expected)==set(a['sourceFile'] for a in m['results'])
 if not probe.exists():
  subprocess.run(['node','--import','tsx','src/main.ts','--language','c-cpp','--dumpAST','--sourcePath',str(D/p/f),'--compileCommands',str(db),'--report',str(probe)],cwd=Path(os.environ['ROOT'])/'engine',check=True)
 single=json.loads(probe.read_text())
 calls=collections.Counter(); defs=collections.Counter(); sizes=collections.Counter()
 for row,t in trees(r,p):
  assert t['_meta']['compilerDump']['argv']==expected[row['sourceFile']]
  if row['sourceFile']==str(D/p/f):
   assert check(t,p)==check(single,p)==names
   assert t['_meta']['compilerDump']['entryId']==single['_meta']['compilerDump']['entryId']
  for n in walk(t):
   ty=n['type']; sizes[ty]+=1
   if ty not in ('CallExpression','FunctionDefinition'):continue
   file,line=pos(n)
   cal=n['callee'] if ty=='CallExpression' else (n.get('id') or {})
   called=cal.get('name') or cal.get('property',{}).get('name') or '<expression>'
   key='|'.join([row['entryId'][:14],os.path.relpath(file,D) if file else '?',str(line),called])
   (calls if ty=='CallExpression' else defs)[key]+=1
  del t
 audit={'assertions':names,'single_and_bulk':True,'inputs_verified':len(expected),'counts':sizes,'calls':calls,'definitions':defs}
 (d.parent/(p+'.audit.json')).write_text(json.dumps(audit,ensure_ascii=False))
 print(p,names,sum(calls.values()),sum(defs.values()),round(time.time()-start,1),flush=True)
