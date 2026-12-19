// Distinguish signed key conversion from an unrelated runtime change.
// Compare all other nodes, including call order, source locations and declaration identity.
const assert=require('node:assert/strict'), fs=require('node:fs'), path=require('node:path')
const {read}=require('../order_check.cjs')
const {digestText}=require('../fingerprint.cjs')
const {D}=process.env
const run=process.argv[2]||'keyed'
const load=(r,s)=>read(path.join(D,r,'draco'+s))
const old=load('strong','.hashes.json'), news=load(run,'.hashes.json')
const rows=load('strong','/manifest.json').results
const summary=[]
function backward(t,row) {
  let count=0
  function walk(n) {
    if(!n||typeof n!=='object')return
    const pos=n._meta?.originalLocation
    if(n.type==='AssignmentExpression' && pos?.sourcefile===row.sourceFile && pos?.start.line===602) {
      const left=n.left, key=left.arguments[0], fn=left.callee.property, map=left.callee.object
      assert.equal(n.operator,'=')
      assert.equal(n.right.property.name,'last_encoded_symbol_id_')
      assert.equal(left._meta.clangStdSubscript,'unordered_map')
      assert.equal(left._meta.clangIndexedReference,'<std::unordered_map.elements>')
      assert.equal(map._meta.clang.type,'std::unordered_map<int, int>')
      assert.equal(map.object.type,'ThisExpression')
      assert.equal(map.property.name,'face_to_split_symbol_map_')
      assert.equal(fn.name,'operator[]')
      assert.equal(left.arguments.length,1)
      assert.equal(key.type,'CastExpression')
      assert.equal(key._meta.clangSignedIndexBits,32)
      assert.equal(key.as.id.name,'int')
      assert.equal(key.expression.type,'CallExpression')
      assert.equal(key.expression.callee.object.name,'face_id')
      assert.equal(key.expression.callee.property.name,'value')
      assert.equal(key.expression.arguments.length,0)
      ++count
      left.callee=fn
      left.arguments=[map,key.expression]
      delete left._meta.clangStdSubscript
      delete left._meta.clangIndexedReference
    }
    for(const k in n)if(k!=='loc' && k!=='_meta')walk(n[k])
  }
  walk(t)
  assert.equal(count,4)
  const unsupported=t._meta.clangBackend.unsupported
  assert.equal(unsupported.assignment_location_semantics+count,row.conversionDiagnostics.assignment_location_semantics)
  unsupported.assignment_location_semantics+=count
  assert.deepEqual(unsupported,row.conversionDiagnostics)
  t._meta.clangBackend.unsupported=row.conversionDiagnostics
  return count
}
assert.deepEqual(Object.keys(old).sort(),Object.keys(news).sort())
for(const row of rows){
  const id=row.entryId
  if(old[id].sha256===news[id].sha256)continue
  assert.ok(row.sourceFile.endsWith('/mesh_edgebreaker_encoder_impl.cc'))
  const original=load('strong','/'+row.output), now=load(run,'/'+row.output)
  const count=backward(now,row)
  // Numbered hashes change when new nodes are inserted. Check syntax, location
  // and references independently of node numbering for this modified TU.
  const semantic=t=>digestText(JSON.stringify(t,(k,v)=>k==='nodehash'?undefined:v)).sha256
  const restored=semantic(now)
  assert.equal(restored,semantic(original))
  summary.push({id,source:path.relative(D,row.sourceFile),line:602,count,restored})
}
assert.equal(summary.length,1)
fs.writeFileSync(path.join(D,'review',run+'-signed-key.json'),JSON.stringify(summary)+'\n')
console.log(summary)
