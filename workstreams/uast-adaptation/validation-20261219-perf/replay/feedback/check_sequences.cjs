// Inspect element identity on identical calls. Track separately the assignment sites
// covered, all newly identified receivers and duplicated header locations.
const {compare,site,walk,identity,bump}=require('./changed.cjs')
const assert=require('node:assert/strict'),fs=require('node:fs')
const {D}=process.env
function sequence(t) {
  const calls=[],writes=new Map()
  walk(t,n=>{
    if(n.type==='AssignmentExpression')writes.set(n.left,n.operator)
    if(n.type==='CallExpression')calls.push(n)
  })
  return calls.map(n=>({
    node:n,callee:identity(n),write:writes.get(n)||'',
    field:n._meta?.clangIndexedReference,seq:n._meta?.clangStdSubscript
  }))
}
function check(a,b,row) {
  const x=sequence(a),y=sequence(b),events=[]
  assert.equal(x.length,y.length,row.sourceFile)
  for (let i=0;i<x.length;i++) {
    const u=x[i],v=y[i]
    if (u.field===v.field && u.seq===v.seq) continue
    assert.ok(!u.field&&!u.seq)
    assert.equal(v.field,'<std::'+v.seq+'.elements>')
    assert.ok(['vector','array','basic_string'].includes(v.seq))
    assert.deepEqual(site(u.node),site(v.node))
    assert.deepEqual(u.node.loc,v.node.loc)
    assert.equal(u.write,v.write)
    assert.equal(u.callee,v.callee)
    assert.ok(['operator[]','at'].includes(v.callee))
    assert.equal(v.node.callee.type,'MemberAccess')
    assert.ok(v.node.callee.property._meta?.clangDeclarationId)
    const before=u.node.callee.type==='MemberAccess'?[u.node.callee.object,...u.node.arguments]:u.node.arguments
    const after=[v.node.callee.object,...v.node.arguments]
    assert.equal(before.length,2)
    assert.equal(after.length,2)
    const forms=args=>args.map(n=>[n.type,n.name,n.value,n._meta?.clang?.type,site(n),n.loc?.start])
    assert.deepEqual(forms(before),forms(after))
    events.push([v.seq,v.callee,v.write,...site(v.node).slice(0,2),v.node.loc.start.column,after[0]._meta?.clang?.type])
  }
  const old=a._meta.clangBackend.unsupported,now=b._meta.clangBackend.unsupported
  const writes=events.filter(e=>e[2]).length
  const diff=(old.assignment_location_semantics||0)-(now.assignment_location_semantics||0)
  assert.equal(writes,diff,row.sourceFile)
  const others=o=>Object.fromEntries(Object.entries(o).filter(([k])=>k!=='assignment_location_semantics'))
  assert.deepEqual(others(old),others(now))
  assert.ok(events.length,row.sourceFile)
  return {events,writes,diagnosticDecrease:diff}
}
const pairs={geos:'fargeo',spatial:'qualitydev',zxing:'quality'}
for(const p of process.argv.slice(2)) {
  const result=compare(pairs[p],'element',p,check)
  const events=Object.values(result.changes).flatMap(x=>x.events)
  const writes=events.filter(e=>e[2])
  const sites=new Set(writes.map(e=>JSON.stringify(e.slice(3,5))))
  const counts={}
  for(const w of writes)bump(counts,w[0]+' '+w[1])
  console.log(p,events.length,writes.length,sites.size,counts)
  fs.writeFileSync(D+'/review/element-'+p+'-sites.json',JSON.stringify(result)+'\n',{flag:'wx'})
}
