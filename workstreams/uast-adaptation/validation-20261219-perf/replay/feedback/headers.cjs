// Reconcile constructor defaults and count newly observed project code.
const {site,walk,identity,bump,batch}=require('./changed.cjs')
const assert=require('node:assert/strict'),fs=require('node:fs'),{D}=process.env
function inspect(t,src) {
  const defaults={},totals={},types={},files=new Set(),methodCalls=[]
  const ids=new Set()
  walk(t,n=>{
    const m=n._meta||{},kind=m.clang?.kind,[path,line]=site(n)
    if(path?.endsWith('.h')) {
      files.add(path)
      if(n.type==='ClassDefinition'||n.type==='FunctionDefinition'||n.type==='CallExpression') bump(totals,n.type)
      if(n.type==='FunctionDefinition'&&m.clang.mangledName) ids.add(m.clang.mangledName)
    }
    if(path===src&&kind==='CXXDefaultInitExpr'&&n.type==='ExpressionStatement') {
      const {left,right}=n.expression
      assert.ok(left.property.name && right.type && n.expression.operator==='=')
      const k=line+':'+left.property.name
      ;(defaults[k] ||= []).push([right.type,right.name??right.value??identity(right),site(right).slice(0,2)])
      if(right.type==='Literal'&&right.value===null)defaults[k].at(-1)[1]=null
    }
    if(path?.endsWith('/common.h')&&line===1400&&kind==='CXXOperatorCallExpr'&&n.type==='CallExpression') {
      methodCalls.push([identity(n),n.arguments.length,n.callee.type,n._meta.clangSameUnitMethod||''])
    }
    if(kind==='ClassTemplatePartialSpecializationDecl'&&n.type==='ClassDefinition') bump(types,identity(n))
  })
  return {totals,files:[...files].sort(),ids:ids.size,defaults,methodCalls,types}
}
function run(label) {
  const old=batch('ordered','capnp'),fix=batch('ctoronly','capnp'),now=batch(label,'capnp')
  const metrics={before:{},after:{},objects:{},operators:{}},entries={}
  for(const [key,row] of now.rows) {
    const file=row.sourceFile.slice(D.length+1)
    const [a,b,c]=[old,fix,now].map(batch=>inspect(batch.read(key),file))
    assert.deepEqual(Object.keys(a.defaults).sort(),Object.keys(b.defaults).sort())
    assert.deepEqual(a.totals,b.totals)
    const restored=[]
    for(const [name,group] of Object.entries(a.defaults)){
      for (const [i,old] of group.entries()){
        if(old[0]!=='Noop')continue
        const value=b.defaults[name][i]
        assert.notEqual(value[0],'Noop')
        bump(metrics.objects,value[0])
        restored.push([name,value,c.defaults[name]?.[i]||null])
      }
    }
    assert.equal(restored.length,rowCount(old,key))
    if(file.endsWith('arena.c++'))for(const line of [28,30])for(const field of ['chunkList','objectList','currentChunk']){
      const k=line+':'+field
      assert.equal(a.defaults[k][0][0],'Noop')
      for(const t of [b,c])assert.deepEqual(t.defaults[k][0].slice(0,2),['Literal',null])
    }
    for(const [totals,summary] of [[a,metrics.before],[c,metrics.after]]){
      for (const [key,value] of Object.entries(totals.totals)) bump(summary,key,value)
    }
    for(const [callee,n,kind,symbol] of c.methodCalls)bump(metrics.operators,[callee,n,kind,!!symbol].join('/'))
    entries[key]={file,restored,before:a.totals,after:c.totals,files:c.files,symbols:c.ids,partialClasses:c.types,operators:c.methodCalls}
  }
  console.log(label,metrics)
  fs.writeFileSync(D+'/review/'+label+'-header-effects.json',JSON.stringify({metrics,entries})+'\n',{flag:'wx'})
}
const rowCount=(batch,key)=>batch.rows.get(key).conversionDiagnostics.CXXDefaultInitExpr||0
for(const label of process.argv.slice(2)) run(label)
