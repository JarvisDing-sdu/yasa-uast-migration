const fs=require('node:fs'),assert=require('node:assert/strict'),{D}=process.env
const {batch,walk,site,bump,identity}=require('./changed.cjs')
const a=batch('location','capnp'), b=batch('folds','capnp')
const tally={},proof={}
function find(t,prior) {
  const slots=[]
  walk(t,n=>{
    if(n._meta?.clang?.kind!=='CXXFoldExpr')return
    if(prior){assert.equal(n.type,'Noop');slots.push(site(n));return}
    if(n.type==='ExpressionStatement') {
      assert.ok(n.expression?._meta?.clangFoldExpression)
      return
    }
    assert.equal(n.type,'TupleExpression')
    const {operator,direction,patternIndex,instantiated}=n._meta.clangFoldExpression
    const [file,line]=site(n),seed=line===855,calls=[]
    assert.ok(file.endsWith('/array.h')&&(seed||line===861))
    assert.equal(operator,',')
    assert.equal(direction,'left')
    assert.equal(instantiated,false)
    assert.equal(patternIndex,seed?1:0)
    assert.equal(n.elements.length,patternIndex+1)
    assert.equal(n.elements[patternIndex].type,'SpreadElement')
    walk(n,o=>{if(o.type==='CallExpression'){const name=identity(o);bump(tally,name);calls.push(name)}})
    assert.equal(calls.length,2*n.elements.length)
    assert.equal(calls.filter(x=>x==='add').length,n.elements.length)
    assert.equal(calls.filter(x=>x==='fwd').length,n.elements.length)
    slots.push({site:site(n),operator,direction,patternIndex,calls})
  })
  return slots
}
for(const [id,r] of a.rows){
  if(!r.conversionDiagnostics.CXXFoldExpr)continue
  const first=find(a.read(id),true),last=find(b.read(id),false)
  assert.equal(first.length,r.conversionDiagnostics.CXXFoldExpr)
  assert.equal(last.length,b.rows.get(id).conversionDiagnostics.CXXFoldExpr)
  assert.deepEqual(first,last.map(x=>x.site))
  proof[id]={items:last,hashes:[a.sums[id].sha256,b.sums[id].sha256]}
}
console.log(Object.keys(proof).length,tally)
fs.writeFileSync(D+'/review/folds-patterns.json',JSON.stringify({tally,proof})+'\n',{flag:'wx'})
