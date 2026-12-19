// Post-hoc localization of differences, independent of aggregate diagnostic counts.
const {compare,identity,site,walk,bump}=require('./changed.cjs')
const fs=require('node:fs'),assert=require('node:assert/strict')
const {proof}=require('./verify_bounds.cjs')
const {D}=process.env
const out=D+'/review'
const stats={}
function check(a,b,r) {
  const events=[],attrs=[],oldCaptures=[],oldFunctions=new Set()
  const parents=new Map()
  walk(a,n=>{
    const m=n._meta||{}
    if(m.clang?.kind==='AttributedStmt')attrs.push(n)
    if(m.cppLambda)oldCaptures.push(n)
    if(m.clang?.kind==='FunctionDecl'&&n.type==='Noop')oldFunctions.add(m.clang.mangledName)
    assert.ok(!m.clangArrayBound)
  })
  walk(b,n=>{if(n._meta?.clang?.kind==='VarDecl'&&n.type==='VariableDeclaration')parents.set(n._meta.clang.id,n)})
  let index=0,lambda=0
  walk(b,n=>{
    const m=n._meta||{}, [file,line]=site(n)
    if(m.clangAttributes?.length && m.clang?.kind!=='AttributedStmt' &&
       ['LoopHintAttr','FallThroughAttr','LikelyAttr','UnlikelyAttr'].some(a=>m.clangAttributes.includes(a)) &&
       attrs[index]?.type===n.type) {
      const prior=attrs[index++]
      assert.deepEqual(prior._meta.clangAttributes,m.clangAttributes)
      assert.equal(site(prior)[0],file)
      events.push(['attributed',file,site(prior)[1],line,m.clang.kind,m.clangAttributes])
    }
    if(m.clangArrayBound) {
      const {declarationId,dimension}=m.clangArrayBound, decl=parents.get(declarationId)
      assert.ok(decl && decl.id?.name && n.type==='ExpressionStatement' && n.expression)
      assert.equal(site(decl)[0],file)
      assert.ok(Number.isInteger(dimension)&&dimension>=0)
      const names=[]
      walk(n.expression,v=>{if(v.type==='Identifier')names.push(v.name)})
      events.push(['extent',file,line,decl.id.name,dimension,n.expression.type,names])
    }
    if(m.cppLambda) {
      const prior=oldCaptures[lambda++]
      assert.deepEqual(site(prior),site(n))
      if(prior._meta.cppLambda.captureSemantics===m.cppLambda.captureSemantics)return
      assert.equal(prior._meta.cppLambda.captureSemantics,'recorded_only')
      assert.equal(m.cppLambda.captureSemantics,'scalar_snapshot')
      const cap=m.cppLambda.captures
      assert.deepEqual(cap.map(c=>c.value),m.clangCaptureInitializers)
      const names=cap.map(c=>c.name)
      if(file.endsWith('/ReadBarcode.cpp')&&line===119){
        assert.deepEqual(names,['r','g','b'])
        assert.deepEqual(cap.map(c=>identity(c.value)),['RedIndex','GreenIndex','BlueIndex'])
        for(const {value} of cap){
          const arg=value.arguments[0]
          assert.equal(identity(arg),'format')
          assert.equal(arg.callee.object.name,'iv')
        }
      }else {
        assert.ok(file.endsWith('/ODDataBarExpandedReader.cpp')&&line===87)
        assert.deepEqual(names,['i','weights'])
        assert.equal(Number(cap[0].value.value),0)
        assert.equal(cap[1].value.name,'weights')
      }
      const uses=[]
      walk(n.body,o=>{if(o.type==='Identifier'&&names.includes(o.name))uses.push(o.name)})
      assert.ok(names.every(x=>uses.includes(x)))
      events.push(['snapshot',file,line,names,uses])
    }
    if(m.clangCoroutine&&oldFunctions.has(m.clang.mangledName)) {
      assert.equal(n.type,'FunctionDefinition')
      const calls=[],yields=[]
      walk(n.body,o=>{
        if(o.type==='CallExpression')calls.push([site(o)[1],identity(o)])
        if(o.type==='YieldExpression')yields.push([site(o)[1],identity(o.argument),o.argument.arguments[0].name])
      })
      assert.ok(file.endsWith('/DMDetector.cpp'))
      if(line===861){
        assert.equal(n.id.name,'DetectNew')
        assert.deepEqual(yields,[[901,'move','res']])
        assert.equal(calls.length,19)
      }else{
        assert.equal(line,960)
        assert.equal(n.id.name,'Detect')
        assert.deepEqual(yields,[[966,'move','r'],[971,'move','r'],[975,'move','r']])
        assert.equal(calls.length,8)
      }
      events.push(['coroutine',file,line,n.id.name,yields,calls])
    }
  })
  assert.equal(lambda,oldCaptures.length)
  assert.equal(index,attrs.length,r.sourceFile)
  if (!events.length)events.push(['supplement',proof(a,b)])
  for(const [kind] of events)bump(stats,kind)
  const before=a._meta.clangBackend.unsupported,after=b._meta.clangBackend.unsupported
  const changes={}
  for (const k of new Set([...Object.keys(before),...Object.keys(after)])) {
    const diff=(after[k]||0)-(before[k]||0)
    if(diff)changes[k]=diff
  }
  return {events,changes}
}
for(const stage of process.argv.slice(2)){
  const before=stage==='qualityextra'?'independent':'stable'
  const projects=fs.readdirSync(D+'/'+stage).filter(p=>p.endsWith('.out')).map(p=>p.slice(0,-4))
  const data=projects.map(p=>compare(before,stage,p,check))
  console.log(stage,data.reduce((n,d)=>n+Object.keys(d.changes).length,0),stats)
  fs.writeFileSync(out+'/'+stage+'-witness.json',JSON.stringify(data)+'\n',{flag:'wx'})
}
