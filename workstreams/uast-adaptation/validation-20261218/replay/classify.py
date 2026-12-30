from look import *
if not __debug__: raise RuntimeError("Run without -O")
def positions(r):
 found=collections.Counter()
 for row,t in trees(r,'re2'):
  for n in walk(t):
   if n['type']!='AssignmentExpression' or n['left']['type']!='CallExpression':continue
   f,l=pos(n)
   a=n['left']
   c=a['callee']; name=c.get('name') or (c.get('property') or {}).get('name')
   args=a['arguments']; obj=c.get('object')
   if obj is None and args: obj,args=args[0],args[1:]
   k=(row['entryId'],os.path.relpath(f,D) if f else '?',l,n['operator'],name,desc(obj),desc(args),desc(n['right']),a.get('_meta',{}).get('clangIndexedReference'))
   found[k]+=1
 return found
a,b=positions('r1'),positions('r2')
print('all',sum(a.values()),sum(b.values()),'lost',sum((a-b).values()),'gained',sum((b-a).values()))
for cnt in (a-b,b-a):
 print(collections.Counter(k[-1] for k in cnt.elements()))
 for k in list(cnt)[:3]:print(str(k)[50:300])
print('positions',collections.Counter(k[1:3] for k in (b-a).elements()))
print('remain',collections.Counter(k[1:3] for k in b.elements() if not k[-1]))
print('equal args',collections.Counter(k[:-1] for k in a.elements())==collections.Counter(k[:-1] for k in b.elements()))
assert sum(a.values()) == sum(b.values()) == 75
assert collections.Counter(k[:-1] for k in a.elements()) == collections.Counter(k[:-1] for k in b.elements())
assert collections.Counter(k[-1] for k in (a-b).elements()) == {None:50}
assert collections.Counter(k[-1] for k in (b-a).elements()) == {'ptr_':50}
assert len({k[1:3] for k in (b-a)})==28
