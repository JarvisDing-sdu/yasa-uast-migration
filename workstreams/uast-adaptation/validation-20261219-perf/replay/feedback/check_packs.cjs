// Check instance ownership in both CLI modes. Comparing sorted SYMBOLS here
// does not alter any of the stored ordered tree comparisons.
const fs=require('node:fs'),assert=require('node:assert/strict'),zlib=require('node:zlib')
const {batch,walk,site,identity,load}=require('./changed.cjs')
const {digestText}=require('../fingerprint.cjs')
const {D}=process.env
const [first='nested',last='packid']=process.argv.slice(2)
function identities(tree) {
  const rows=[]
  walk(tree,n=>{
    if(n.type!=='ClassDefinition'||!identity(n).startsWith('GetFunctorStartAddress<'))return
    const [header,line]=site(n)
    assert.equal(header,'capnp/c++/src/kj/async-inl.h')
    assert.ok(line===661||line===682)
    const methods=[]
    walk(n,m=>{
      if (m.type!=='FunctionDefinition'||identity(m)!=='apply') return
      assert.equal(m._meta.qualifiedName,'kj::_::'+identity(n)+'::apply')
      const symbol=m._meta.clang.mangledName
      assert.ok(symbol && symbol.startsWith('_Z'))
      methods.push(symbol)
    })
    rows.push([identity(n),line,methods.sort()])
  })
  return rows.sort((a,b)=>JSON.stringify(a).localeCompare(JSON.stringify(b),'en'))
}
const before=batch(first,'capnp'),after=batch(last,'capnp')
assert.deepEqual([...before.rows.keys()].sort(),[...after.rows.keys()].sort())
const singles=new Map(load(D+'/review/'+last+'-single-capnp.json').results.map(r=>[r.entry,r]))
const symbols=rows=>rows.flatMap(c=>c[2]).sort()
const results=[]
let separate=0
for(const [key,row] of after.rows) {
  assert.equal(row.sourceFile,before.rows.get(key).sourceFile)
  const left=identities(before.read(key)),right=identities(after.read(key))
  const record=singles.get(key)
  assert.equal(record.bulk,after.sums[key].sha256)
  assert.equal(record.equal,record.bulk===record.single)
  if(!record.equal) {
    const raw=zlib.zstdDecompressSync(fs.readFileSync(D+'/'+last+'/single/capnp/'+key+'.json.zst')).toString('utf8')
    assert.equal(digestText(raw).sha256,record.single)
    assert.deepEqual(identities(JSON.parse(raw)),right)
    separate++
  }
  assert.equal(left.length,right.length)
  assert.deepEqual(symbols(left),symbols(right))
  if(!left.length) continue
  assert.ok(left.every(x=>x[0]==='GetFunctorStartAddress<?>'))
  assert.equal(new Set(right.map(v=>v[0])).size,right.length)
  assert.ok(right.every(x=>!x[0].includes('?')))
  assert.ok(right.some(x=>x[0]==='GetFunctorStartAddress<>'))
  results.push({entry:key,file:record.file,before:before.sums[key].sha256,after:record.bulk,
                single:record.single,instances:right})
}
assert.equal(results.length,5)
assert.ok(results.some(row=>row.instances.some(c=>c[0]==='GetFunctorStartAddress<unsigned long &&>')))
const report={first,last,units:before.rows.size,separate,results}
fs.writeFileSync(D+'/review/'+last+'-packs.json',JSON.stringify(report),{flag:'wx'})
console.log(first,last,report.units,separate,results.length,
  results.reduce((n,r)=>n+r.instances.length,0),results.reduce((n,r)=>n+symbols(r.instances).length,0))
