// Supplement the frozen first-level fingerprint. Never revise its mismatch count.
const assert = require('node:assert/strict')
const fs = require('node:fs'), path = require('node:path')
const {digestText} = require('../fingerprint.cjs')
const {read} = require('../order_check.cjs')
const {D} = process.env
const originalPath = 'abseil/absl/types/internal/span.h'
const source = fs.readFileSync(path.join(D,originalPath),'utf8').split('\n')
assert.match(source[76],/template <typename T, size_t N>/)
assert.match(source[77],/struct ElementType<T \(&\)\[N\]>/)
const target = 'ElementType<T (&)[N]>'
function emittedHashes(rec) {
  return [rec._meta.nodehash,rec.id._meta.nodehash]
}
function project(record) {
  const oldName=record.id.name
  const hashes=emittedHashes(record)
  assert.ok(hashes.every(h=>/^[a-f0-9]{32}$/.test(h)))
  record._meta.qualifiedName=record._meta.qualifiedName.slice(0,-oldName.length)+target
  record.id.name=target
  // These two nodes include the changed spelling in their hash input.
  // Save both hashes for this attribution only. Keep all descendants intact.
  record._meta.nodehash='specialization'
  record.id._meta.nodehash='specialization-id'
  return hashes
}
function bounds(tree) {
  const found=[]
  for(const record of tree.body) {
    if(record.type!=='ClassDefinition' || record._meta?.clang?.kind!=='ClassTemplatePartialSpecializationDecl')continue
    const loc=record._meta.originalLocation
    if(!loc || path.relative(D,loc.sourcefile)!==originalPath || loc.start.line!==77)continue
    assert.equal(record.id._meta.originalLocation.start.line,78)
    const old=record.id.name
    assert.ok(record._meta.qualifiedName.endsWith('::'+old))
    found.push(old)
  }
  return found
}
// Give each typeAliasDeclId an unambiguous tagged encoding so its address participates
// in the same one-to-one renaming as all declarations and their references. Nothing
// is dropped, including nodehash, the original field name, order and locations.
function aliasProof(tree) {
  const text=JSON.stringify(tree)
  const seen=[]
  assert.ok(!text.includes('"_checkedAlias"'))
  const withAliases=text.replace(/"typeAliasDeclId":"(0x[0-9a-f]+)"/g,(_,id)=>{
    seen.push(id)
    return '"typeAliasDeclId":{"_checkedAlias":true,"id":"'+id+'"}'
  })
  return {aliases:seen.length,distinctAliases:new Set(seen).size,...digestText(withAliases)}
}

function proof(left,right) {
  const alias=aliasProof(left),other=aliasProof(right)
  assert.equal(alias.aliases,other.aliases)
  const result={aliases:alias.aliases,distinctAliases:alias.distinctAliases}
  if(alias.sha256===other.sha256) {
    assert.ok(alias.aliases)
    return {...result,proof:'typeAliasDeclId',digest:alias.sha256}
  }
  const errors=[left,right].map(tree=>tree._meta.compilerDump.compilerStderr)
  const [less,more]=[...errors].sort((a,b)=>a.length-b.length)
  assert.ok(more.startsWith(less))
  const extra=more.slice(less.length)
  assert.ok(!/error:/.test(extra))
  assert.equal((extra.match(/warning:/g)||[]).length,1)
  assert.match(extra,/type_traits.h:527:22: warning: builtin __is_trivially_relocatable is deprecated;.*-Wdeprecated-builtins/)
  assert.ok(extra.endsWith('1 warning generated.\n'))
  // Compare the entire remaining tree. Preserve both diagnostics in this separate record.
  right._meta.compilerDump.compilerStderr=left._meta.compilerDump.compilerStderr
  assert.equal(alias.sha256,aliasProof(right).sha256)
  return {...result, proof:'different compiler warning',errors,digest:alias.sha256}
}

function single(label) {
  const prefix=path.join(D,'review',label)
  const index=read(prefix+'-single-abseil.json')
  const output=[]
  for(const row of index.results.filter(r=>!r.equal)) {
    const [a,b]=['abseil','single/abseil'].map(dir=>read(path.join(D,label,dir,row.entry+'.json')))
    assert.equal(digestText(JSON.stringify(a)).sha256,row.bulk)
    assert.equal(digestText(JSON.stringify(b)).sha256,row.single)
    const x=bounds(a),y=bounds(b)
    if(label!=='fresh')assert.ok([...x,...y].every(v=>v===target))
    const record={entry:row.entry,file:row.file,bulk:x,single:y}
    if(label==='fresh' && JSON.stringify(x)!==JSON.stringify(y)) {
      const updated=read(path.join(D,'bound/abseil',row.entry+'.json'))
      assert.deepEqual(bounds(updated),[target])
      const prior=read(path.join(D,'review/bound-single-abseil.json')).results.find(r=>r.entry===row.entry)
      record.correction={source:target,exact:prior.equal,previousHashes:[]}
      for(const item of [a,b]) for(const rec of item.body) {
        if(rec.id?.name===x[0] || rec.id?.name===y[0]) {
          record.correction.previousHashes.push(project(rec))
        }
      }
      if(aliasProof(a).sha256===aliasProof(b).sha256) {
        output.push({...record,proof:'source parameter',aliases:aliasProof(a).aliases})
        continue
      }
    }
    output.push({...record,...proof(a,b)})
  }
  assert.equal(output.length,index.diff)
  fs.writeFileSync(prefix+'-supplement-abseil.json',JSON.stringify(output,null,2)+'\n')
  console.log(label,'abseil',JSON.stringify(output.reduce((a,r)=>(a[r.proof]=(a[r.proof]||0)+1,a),{})))
}

function changed() {
  const [old,now]=['fresh','bound'].map(label=>read(path.join(D,label,'abseil.hashes.json')))
  const records=[]
  for(const id of Object.keys(old)) {
    if(old[id].sha256===now[id].sha256)continue
    const [a,b]=['fresh','bound'].map(label=>read(path.join(D,label,'abseil',id+'.json')))
    const x=bounds(a), y=bounds(b)
    assert.deepEqual(y,x.length?[target]:[])
    const hashes=[]
    for(const record of a.body) if(x.length && record.id?.name===x[0]){
      assert.match(record.id.name,/^ElementType<type-parameter-0-0 \(&\)\[\w+\]>$/)
      hashes.push(project(record))
    }
    for(const record of b.body) if(y.length && record.id?.name===target) hashes.push(project(record))
    const equal=aliasProof(a).sha256===aliasProof(b).sha256
    assert.ok(equal || !x.length)
    const extra=equal ? {aliases:aliasProof(a).aliases} : proof(a,b)
    records.push({entry:id,old:x,updated:y,hashes,remainingMatch:equal,...extra})
  }
  fs.writeFileSync(path.join(D,'review/bound-source-abseil.json'),JSON.stringify(records,null,2)+'\n')
  console.log('class specializations',records.filter(r=>r.updated.length).length,'of',records.length,'differences')
}
if(require.main===module)for(const label of process.argv.slice(2)) {
  if(label==='changed')changed()
  else single(label)
}
module.exports={aliasProof,proof}
