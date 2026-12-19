// Supplement the strict dump fingerprints. Do not sort declarations or strip any subtrees.
// Preserve all aliases for declaration IDs and any address referenced outside a node's own
// Clang expression/statement metadata. Record every other split/merge as an observation.
const fs = require('node:fs'), assert = require('node:assert/strict')
const {createHash} = require('node:crypto')
const {read} = require('../order_check.cjs')
const {digestText} = require('../fingerprint.cjs')
const {walk,identity,bump} = require('./changed.cjs')
const {D}=process.env
const hash = s => createHash('sha256').update(s).digest('hex')
const nodeId = /((?<!\\)"clang":\{"kind":"([A-Za-z0-9_]+)","id":)"(0x[0-9a-f]+)"/g
const addresses = /(?<!\\)"(id|clangDeclarationId|declarationId|declaration|selected|declared|specializationDeclId|clangAutomaticDestructor|inheritedFrom|typeAliasDeclId|binding|clangBindingId|clangReferenceField)":"(0x[0-9a-f]+)"/g

function links(text, dropped) {
  const ids = new Map(), counts = {}, keys = {}
  const filtered = text.replace(nodeId, (whole, prefix, kind, id) => {
    if (!dropped.has(id)) return whole
    assert.ok(/(Literal|Expr|Stmt|Operator)$/.test(kind), kind)
    assert.equal(dropped.get(id), kind)
    bump(counts, kind)
    return prefix + '"@' + kind + '"'
  })
  // An ID used as a declaration or reference, even under a not-yet-supported
  // property, must never have been removed from expression-only metadata.
  for (const m of filtered.matchAll(/(?<!\\)"(0x[0-9a-f]+)"/g)) assert.ok(!dropped.has(m[1]))
  const normalized = filtered.replace(addresses, (orig, role, id) => {
    if (id === '0x0') return orig
    bump(keys, role)
    if (!ids.has(id)) ids.set(id, ids.size + 1)
    return '"' + role + '":"@' + ids.get(id) + '"'
  }).replace(/(?<!\\)"(nativeAttemptMs|fallbackMs|totalMs)":\d+/g, '"$1":0')
  return {hash:hash(normalized), idCount:ids.size, roles:keys, removed:dropped.size, occurrences:counts}
}
function split(left,right) {
  const x=left.matchAll(nodeId), y=right.matchAll(nodeId), px=new Map(), py=new Map()
  const a=new Map(),b=new Map(), pairs=[]
  for (;;) {
    const l=x.next().value, r=y.next().value
    if (!l && !r) break
    if (!l || !r || l[2]!==r[2]) return null
    const kind=l[2], i=l[3], j=r[3]
    if (!/(Literal|Expr|Stmt|Operator)$/.test(kind) || i==='0x0'||j==='0x0') continue
    pairs.push([i,j,kind])
    if(px.has(i) && px.get(i)!==j) a.set(i,kind)
    if(py.has(j) && py.get(j)!==i) b.set(j,kind)
    px.set(i,j)
    py.set(j,i)
  }
  // Include both sides of the split, not any unrelated expression identities.
  let size=-1
  while(size!==a.size+b.size) {
    size=a.size+b.size
    for(const [i,j,kind] of pairs) if(a.has(i)||b.has(j)) {a.set(i,kind); b.set(j,kind)}
  }
  return [a,b]
}
function shape(t) {
  const nodes={},symbols={},classes={},calls={},functions={}
  walk(t,n=>{
    const a=n._meta?.clang||{}
    const point=[n.type,a.kind,n.loc?.start?.line,n.loc?.start?.column,n.loc?.end?.line,n.loc?.end?.column].join(' ')
    bump(nodes,point)
    if(a.mangledName)bump(symbols,point+' '+a.mangledName)
    if(n.type==='ClassDefinition')bump(classes,point+' '+identity(n))
    if(n.type==='CallExpression')bump(calls,point+' '+identity(n)+' '+n.arguments.length)
    if(n.type==='FunctionDefinition') {
      const body=[]
      walk(n.body,v=>body.push([v.type,v.operator,typeof v.value==='object'?null:v.value,v.name,identity(v),v.loc?.start?.line]))
      bump(functions,point+' '+a.mangledName+' '+hash(JSON.stringify(body)))
    }
  })
  return {nodes,symbols,classes,calls,functions,diagnostics:t._meta.clangBackend.unsupported||{}}
}
function inspect(r,p,row) {
  const file=row.entry+'.json'
  const trees=['','single/'].map(side=>read(D+'/'+r+'/'+side+p+'/'+file))
  const raw=trees.map(t=>JSON.stringify(t))
  assert.deepEqual(raw.map(s=>digestText(s).sha256),[row.bulk,row.single])
  const [a,b]=trees.map(shape), changes={}
  for (const k of Object.keys(a)) {
    const keys=[...new Set([...Object.keys(a[k]),...Object.keys(b[k])])].filter(key=>a[k][key]!==b[k][key])
    if(keys.length)changes[k]={distinct:keys.length,
      delta:keys.reduce((v,key)=>v+Math.abs((a[k][key]||0)-(b[k][key]||0)),0),
      sample:keys.slice(0,3).map(key=>[key.slice(0,152),a[k][key]||0,b[k][key]||0])}
  }
  const record = {entry:row.entry,file:row.file,bulk:row.bulk,single:row.single,changes,match:false}
  if (Object.keys(changes).length) return record
  const isolated=split(...raw)
  if(!isolated)return record
  try {
    const proof=raw.map((s,i)=>links(s,isolated[i]))
    record.proof=proof
    record.match=proof[0].hash===proof[1].hash
  } catch(error) {
    record.failure=error.message.split('\n')[0].slice(0,160)
  }
  return record
}
function compare(phase, project) {
  const prefix=D+'/review/'+phase
  const rows=read(prefix+'-single-'+project+'.json')
  const out=rows.results.filter(row=>!row.equal).map(row=>inspect(phase,project,row))
  assert.equal(out.length,rows.diff)
  const issues=out.filter(row=>!row.match), kinds={}
  for(const item of out) for(const key of Object.keys(item.proof?.[0].occurrences||{}))bump(kinds,key)
  console.log(phase,project,rows.total,rows.diff,issues.length,JSON.stringify(kinds),
    issues.slice(0,5).map(e=>e.file.split('/').pop()+' '+(e.failure||Object.keys(e.changes).join('+')||'links/order')).join(', '))
  fs.writeFileSync(prefix+'-structure-'+project+'.json',JSON.stringify(out)+'\n',{flag:'wx'})
}
module.exports = {links,split}
if (require.main === module) for(const arg of process.argv.slice(2))compare(...arg.split('/'))
