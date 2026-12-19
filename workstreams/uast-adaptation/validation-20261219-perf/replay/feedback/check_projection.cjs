// Verify the two compiler-selected functions for each recovered value.
// Reversing just the new metadata and the corresponding warning delta must
// restore the old whole-tree fingerprint, including expression order.
const assert=require('node:assert/strict'), fs=require('node:fs'), path=require('node:path')
const {read}=require('../order_check.cjs')
const {digestText}=require('../fingerprint.cjs')
const {D}=process.env
const version=process.argv[2]||'strong'
const files=new Map()
function source(node) {
  const {sourcefile,start}=node._meta.originalLocation
  if (!files.has(sourcefile)) files.set(sourcefile,fs.readFileSync(sourcefile,'utf8').split('\n'))
  return [path.relative(D,sourcefile),start.line,files.get(sourcefile)[start.line-1].trim()]
}
function changes(tree,before,row) {
  const stack=[tree], defs=new Map(), targets=new Set(), calls=[]
  while(stack.length) {
    const node=stack.pop()
    if (!node || typeof node!=='object')continue
    if (node.type==='AssignmentExpression') targets.add(node.left)
    if (node.type==='FunctionDefinition' && node._meta?.clang?.id) defs.set(node._meta.clang.id,node)
    if (node._meta?.clangIndexProjection) calls.push(node)
    for (const k in node)if(k!=='loc' && k!=='_meta')stack.push(node[k])
  }
  const records=[]
  function resolve(call,symbol) {
    assert.equal(call.type,'CallExpression')
    assert.equal(call._meta.clangSameUnitMethod,symbol)
    const fn=defs.get(call.callee.property._meta.clangDeclarationId)
    assert.ok(fn)
    assert.equal(fn._meta.clang.mangledName,symbol)
    assert.equal(fn.body.body.length,1)
    assert.equal(fn.body.body[0].type,'ReturnStatement')
    return [fn,fn.body.body[0].argument]
  }
  for(const call of calls) {
    const {clangStoragePath:p, clangIndexProjection:reader}=call._meta
    assert.deepEqual(p,['vector_','<std::vector.elements>',0])
    const [outer,op]=resolve(call,call._meta.clangSameUnitMethod)
    assert.equal(outer.parameters.length,1)
    assert.equal(call.arguments.length,1)
    assert.equal(op._meta.clangStdSubscript,'vector')
    assert.equal(op.callee.object.property.name,p[0])
    assert.equal(op.callee.object.object.type,'ThisExpression')
    const k=op.arguments[0]
    assert.equal(k.callee.object._meta.clangDeclarationId,outer.parameters[0].id._meta.clangDeclarationId)
    const [getter,field]=resolve(k,reader.getter)
    assert.equal(k.arguments.length,0)
    assert.equal(field.type,'MemberAccess')
    assert.equal(field.object.type,'ThisExpression')
    assert.equal(field.property.name,reader.field)
    const a=source(op),b=source(field)
    assert.match(a[2],/return vector_\[index.value\(\)\];/)
    assert.match(b[2],/return value_;/)
    records.push({site:source(call),operator:a,getter:b,write:targets.has(call)})
    delete call._meta.clangStoragePath
    delete call._meta.clangIndexProjection
  }
  const delta=records.filter(c=>c.write).length
  const counts=tree._meta.clangBackend.unsupported
  if(delta) {
    assert.equal((counts.assignment_location_semantics||0)+delta,before.conversionDiagnostics.assignment_location_semantics)
    // Preserve insertion order of the original diagnostic categories for replay.
    counts.assignment_location_semantics=before.conversionDiagnostics.assignment_location_semantics
    assert.deepEqual(counts,before.conversionDiagnostics)
    tree._meta.clangBackend.unsupported=before.conversionDiagnostics
    tree._meta.clangBackend.status='partial'
  }
  return records
}
const load=(ver,file)=>read(path.join(D,ver,file))
const hashes=load('fresh','draco.hashes.json'),updated=load(version,'draco.hashes.json')
const rows=load('fresh','draco/manifest.json').results
const data=[]
let writes=0,total=0
for(const row of rows) {
  const id=row.entryId
  if(hashes[id].sha256===updated[id].sha256)continue
  const t=load(version,'draco/'+row.output)
  const records=changes(t,row)
  assert.ok(records.length)
  const digest=digestText(JSON.stringify(t)).sha256
  assert.equal(digest,hashes[id].sha256,row.sourceFile)
  data.push({entry:id,source:path.relative(D,row.sourceFile),records,digest})
  total+=records.length
  writes+=records.filter(r=>r.write).length
}
assert.equal(writes,55)
const result={total,writes,affected:data.length,sites:new Set(data.flatMap(r=>r.records.filter(q=>q.write).map(q=>q.site.slice(0,2).join('#')))).size}
fs.writeFileSync(path.join(D,'review',version+'-projection.json'),JSON.stringify({...result,data})+'\n')
console.log(result)
