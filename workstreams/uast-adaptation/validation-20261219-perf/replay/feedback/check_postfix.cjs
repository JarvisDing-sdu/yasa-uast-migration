// Compare ALL data except the explicitly enumerated changes of presumed source line.
// Split expression IDs are accepted only when there is no declaration or reference to them.
const fs=require('node:fs'), assert=require('node:assert/strict')
const {D}=process.env, {compare,walk,site}=require('./changed.cjs')
const {links,split}=require('./structure.cjs')
const results=[]
for(const [project,base,file,from,to,expected] of [
  ['zstd','cproof','zstd_opt.c',1380,1381,['ExpressionStatement','CastExpression','Identifier']],
  ['capnp','folds','filesystem-disk-unix.c++',1126,1128,['ScopedStatement','ReturnStatement','Literal']]
]) {
  const output=compare(base,'postfix',project,(before,after,row)=>{
    const nodes=[],positions=[]
    walk(before,n=>nodes.push(n))
    let i=0
    walk(after,n=>{
      const old=nodes[i++]
      assert.equal(n.type,old.type)
      const a=site(old),b=site(n)
      if(a[1]===b[1])return
      assert.ok(row.sourceFile.endsWith('/'+file))
      assert.ok(a[0].endsWith('/'+file))
      assert.equal(a[0],b[0])
      assert.deepEqual([a[1],b[1]],[from,to])
      assert.equal(n._meta.originalColumnKnown,false)
      positions.push({type:n.type,from,to})
      n._meta.originalLocation.start.line=from
    })
    assert.equal(i,nodes.length)
    assert.deepEqual(positions.map(p=>p.type),row.sourceFile.endsWith('/'+file)?expected:[])
    const text=[before,after].map(t=>JSON.stringify(t))
    const isolated=split(...text)
    assert.ok(isolated)
    const proof=text.map((t,j)=>links(t,isolated[j]))
    assert.equal(proof[0].hash,proof[1].hash)
    return {positions,proof}
  })
  const affected=Object.values(output.changes).filter(x=>x.positions.length)
  assert.equal(affected.length,1)
  console.log(project,output.units,Object.keys(output.changes).length,affected[0].file,affected[0].positions.length)
  results.push(output)
}
fs.writeFileSync(D+'/review/postfix-locations.json',JSON.stringify(results)+'\n',{flag:'wx'})
