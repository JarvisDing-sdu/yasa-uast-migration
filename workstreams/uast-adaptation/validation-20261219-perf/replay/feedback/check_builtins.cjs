// Reconcile each literal recovered at a former Noop, anchored to the same source statement.
const {batch,walk,site,bump}=require('./changed.cjs')
const {D}=process.env,fs=require('node:fs'),assert=require('node:assert/strict')
function inspect(t) {
  const kinds=['TypeTraitExpr','SourceLocExpr']
  const slots={TypeTraitExpr:[],SourceLocExpr:[]}
  const declared=new Set()
  walk(t,n=>{
    if(n.type==='VariableDeclaration'&&n._meta?.isParameter)walk(n.init,e=>declared.add(e))
    const c=n._meta?.clang||{}
    if(!kinds.includes(c.kind))return
    const original=site(n)
    const loc=[n.loc?.start?.line,n.loc?.start?.column,...original.slice(0,2)]
    const source=n._meta?.clangSourceLocation
    slots[c.kind].push({loc,kind:n.type,value:n.value,source,declaration:declared.has(n)})
    if(n.type==='Literal') {
      if(c.kind==='TypeTraitExpr')assert.equal(typeof n.value,'boolean')
      else {
        assert.ok(!declared.has(n))
        assert.ok(source)
        if(source==='line')assert.ok(Number.isInteger(n.value))
        else assert.equal(typeof n.value,'string')
      }
    }
  })
  return slots
}
const stages=['links','traits','location'],[a,b,c]=stages.map(s=>batch(s,'capnp'))
const changes={},totals={},sites={}
for(const [id,row] of a.rows) {
  const records=[a,b,c].map(r=>r.rows.get(id))
  const slots=[a,b,c].map(r=>inspect(r.read(id)))
  const entries=[]
  for(const [i,tag] of ['TypeTraitExpr','SourceLocExpr'].entries()){
    const prior=slots[i][tag], revised=slots[i+1][tag]
    assert.deepEqual(slots[1-i][tag],slots[2-i][tag])
    assert.equal(prior.length,revised.length)
    let n=0
    prior.forEach((x,j)=>{
      const y=revised[j]
      assert.deepEqual(x.loc,y.loc)
      if(x.kind===y.kind) {
        assert.deepEqual(x,y)
        if(x.kind==='Noop')bump(totals,tag+'-unresolved'+(y.declaration?'-parameter':''))
        return
      }
      assert.equal(x.kind,'Noop')
      assert.equal(y.kind,'Literal')
      assert.equal(y.declaration,x.declaration)
      bump(totals,y.source??('trait-'+y.value))
      bump(sites,y.loc.slice(2).join(':'))
      entries.push(y)
      n++
    })
    assert.equal(n,(records[i].conversionDiagnostics[tag]||0)-(records[i+1].conversionDiagnostics[tag]||0))
  }
  changes[id]={from:row.sourceFile.slice(D.length+1),digests:[a,b,c].map(r=>r.sums[id].sha256),entries}
}
console.log(JSON.stringify(totals),Object.keys(sites).length)
fs.writeFileSync(D+'/review/locations-traits.json',JSON.stringify({changes,totals,sites})+'\n',{flag:'wx'})
