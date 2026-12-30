// Compare the late static member at both export modes, and retain a per-unit
// account of all other changes to the method/address annotations.
const {batch,site,walk,bump}=require('./changed.cjs')
const {digestText}=require('../fingerprint.cjs')
const {read}=require('../order_check.cjs')
const {D}=process.env,fs=require('node:fs'),assert=require('node:assert/strict')
function extract(t) {
  const matching=[],counts={},definitions=new Map()
  walk(t,n=>{
    const meta=n._meta || {}
    for (const tag of ['clangStaticMethodAddress','clangSameUnitMethod','clangDirectMethod','clangStoragePath'])
      if(meta[tag])bump(counts,tag)
    if (n.type==='FunctionDefinition' && meta.clang?.id && meta.clang?.mangledName)
      definitions.set(meta.clang.id,meta.clang.mangledName)
    if(n.type==='CallExpression' && site(n)[0]?.endsWith('/units.h') && site(n)[1]===377 &&
      n.callee.name==='get' && (n.callee._meta.clang?.kind==='DeclRefExpr'))matching.push(n)
  })
  return {counts,at377:matching.map(n=>{
    const meta=n.callee._meta
    const symbol=definitions.get(meta.clangDeclarationId)
    return [symbol,meta.clangStaticMethodAddress?.symbol,meta.clangDirectMethod,n._meta.clangSameUnitMethod]
  })}
}
const stages=['instances','links'],summary={}
for (const label of stages) {
  const bulk=batch(label,'capnp'), pairs=read(D+'/review/'+label+'-single-capnp.json')
  const witness={}
  for (const row of pairs.results) {
    const a=extract(bulk.read(row.entry))
    let b=a
    if (!row.equal) {
      const other=read(D+'/'+label+'/single/capnp/'+row.entry+'.json')
      assert.equal(digestText(JSON.stringify(other)).sha256,row.single)
      b=extract(other)
    }
    if(label==='links')assert.deepEqual(a,b)
    witness[row.entry]={file:row.file,bulk:a,single:b}
    if(row.file.endsWith('/filesystem-disk-unix.c++'))console.log(label,a.at377,b.at377)
  }
  summary[label]=witness
}
const record=Object.values(summary.links).find(w=>w.file.endsWith('/filesystem-disk-unix.c++'))
assert.ok(record.bulk.at377.length)
for (const arr of record.bulk.at377)assert.ok(arr[0]&&arr.every(v=>v===arr[0]))
assert.ok(Object.values(summary.instances).some(w=>JSON.stringify(w.bulk)!==JSON.stringify(w.single)))
fs.writeFileSync(D+'/review/links-methods.json',JSON.stringify(summary)+'\n',{flag:'wx'})
