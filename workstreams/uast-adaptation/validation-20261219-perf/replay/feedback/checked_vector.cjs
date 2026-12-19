const {D}=process.env,{batch,identity,walk,site}=require('./changed.cjs')
const fs=require('node:fs'),assert=require('node:assert/strict')
const [edition='checkedvector']=process.argv.slice(2)
const a=batch('element','zxing'),b=batch(edition,'zxing')
function inspect(t) {
  const writes=[],methods=new Map()
  walk(t,n=>{
    if (n.type==='FunctionDefinition' && n._meta?.clang?.mangledName)
      methods.set(n._meta.clang.mangledName,n)
    if(n.type!=='AssignmentExpression' || n.left?.type!=='CallExpression' ||
       identity(n.left)!=='get' || !site(n)[0]?.endsWith('/BitMatrix.h') || site(n)[1]!==84)return
    writes.push(n.left)
  })
  return writes.map(call=>{
    const target=call._meta.clangSameUnitMethod, get=methods.get(target)
    assert.ok(target && get && call.arguments.length===1)
    const follow=fn=>{
      const calls=[]
      walk(fn.body,n=>{if(n.type==='CallExpression')calls.push(n)})
      assert.equal(calls.length,1)
      return calls[0]
    }
    const forward=follow(get)
    const checked=follow(methods.get(forward._meta.clangSameUnitMethod))
    assert.equal(checked.callee.property.name,'at')
    assert.equal(checked.callee.object.property.name,'_bits')
    assert.equal(checked._meta.clangStdSubscript,'vector')
    assert.equal(call.callee.object.type,'ThisExpression')
    const args=[]
    walk(call.arguments[0],n=>args.push([n.type,n.operator,n.name,n.property?.name]))
    return {site:site(call),target,forward:forward._meta.clangSameUnitMethod,
      args,storage:[call,forward].map(c=>c._meta.clangStoragePath)}
  })
}
const proof={}
for (const [key,r] of a.rows) {
  if(!r.conversionDiagnostics.assignment_location_semantics)continue
  const prev=inspect(a.read(key)), now=inspect(b.read(key))
  assert.equal(prev.length,now.length)
  const n=r.conversionDiagnostics.assignment_location_semantics-(b.rows.get(key).conversionDiagnostics.assignment_location_semantics||0)
  if(edition==='checkedvector')assert.equal(n,now.length)
  for(const [i,entry] of now.entries()) {
    assert.deepEqual(prev[i].storage,[undefined,undefined])
    assert.deepEqual(entry.storage,[['_bits','<std::vector.elements>',0],['_bits','<std::vector.elements>',0]])
    assert.deepEqual({...entry,storage:null},{...prev[i],storage:null})
  }
  if(now.length)proof[key]={file:r.sourceFile.slice(D.length+1),digests:[a,b].map(x=>x.sums[key].sha256),entries:now}
}
console.log(edition,Object.keys(proof).length,Object.values(proof).reduce((n,y)=>n+y.entries.length,0))
fs.writeFileSync(D+'/review/'+edition+'-checked-vector.json',JSON.stringify(proof)+'\n',{flag:'wx'})
