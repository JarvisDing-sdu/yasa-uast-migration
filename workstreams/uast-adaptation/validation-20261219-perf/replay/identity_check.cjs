// Post-hoc attribution. Preserve raw and predeclared results alongside this report.
const fs = require('node:fs')
const assert = require('node:assert/strict')
const path = require('node:path')
const {read, scrub} = require('./order_check.cjs')
const {digestText} = require('./fingerprint.cjs')
const {D} = process.env
const pattern = /("clang":\{"kind":"(IntegerLiteral|CXXBoolLiteralExpr|CompoundStmt)","id":)"(0x[0-9a-f]+)"/g

// Require an address split or merge, rather than blanket-removing all IDs.
function mismatches(left, right) {
  const a=left.matchAll(pattern), b=right.matchAll(pattern)
  const paired=new Map(),changed=new Map()
  for(;;) {
    const x=a.next().value, y=b.next().value
    if(!x || !y) { assert.equal(!!x,!!y); break }
    assert.equal(x[2],y[2])
    const key=x[3], value=y[3]
    if(!paired.has(key)) paired.set(key,value)
    else if(paired.get(key)!==value) changed.set(key,x[2])
  }
  return changed
}

function compareIdentity(left,right) {
  // Build classes of corresponding IDs, including the singleton side of each split.
  const a=mismatches(left,right), b=mismatches(right,left)
  assert.ok(a.size || b.size, 'No split/merge of the allowed statement identities')
  const first=left.matchAll(pattern), second=right.matchAll(pattern)
  for (const x of first) {
    const y=second.next().value
    if (a.has(x[3]) || b.has(y[3])) {
      a.set(x[3],x[2])
      b.set(y[3],y[2])
    }
  }
  function isolate(text,ids) {
    const counts={}, positions=new Map(), empty=new Set()
    const stripped=text.replace(pattern,(match,prefix,kind,id)=>{
      if(!ids.has(id)) return match
      assert.equal(ids.get(id),kind)
      counts[kind]=(counts[kind]||0)+1
      return prefix+'"@'+kind+'"'
    })
    for(const token of stripped.matchAll(/"(0x[\da-f]+)"/g))
      assert.ok(!ids.has(token[1]),'removed address also occurs in another role')
    const stack=[JSON.parse(text)]
    while(stack.length) {
      const n=stack.pop(), m=n._meta?.clang
      if(m && ids.has(m.id)) {
        assert.equal(m.kind,ids.get(m.id))
        if(m.kind==='CompoundStmt') {
          assert.equal(n.type,'ScopedStatement')
          assert.ok(Array.isArray(n.body))
          if(!n.body.length) empty.add(m.id)
          else assert.ok(n.body.some(c=>c.type==='ScopedStatement' && !c.body.length && c._meta?.clang?.id===m.id))
        } else {
          assert.equal(n.type,'Literal')
          assert.equal(typeof n.value,m.kind==='CXXBoolLiteralExpr'?'boolean':'number')
        }
        assert.ok(n.loc?.start && n.loc?.end)
        const fingerprint=JSON.stringify([n.type,n.value,n.loc,m.type])
        if(positions.has(m.id)) assert.equal(positions.get(m.id),fingerprint)
        else positions.set(m.id,fingerprint)
      }
      for(const k in n) if(n[k] && typeof n[k]==='object') stack.push(n[k])
    }
    assert.equal(positions.size,ids.size)
    for(const [id,kind] of ids) if(kind==='CompoundStmt') assert.ok(empty.has(id))
    return {digest:digestText(stripped).sha256,counts,addresses:ids.size}
  }
  const p=isolate(left,a),q=isolate(right,b)
  assert.deepEqual(p.counts,q.counts)
  assert.equal(p.digest,q.digest,'other differences remain')
  return [p,q]
}
module.exports={compareIdentity}
if(require.main===module) {
  const [run,...projects]=process.argv.slice(2)
  for(const p of projects) {
    const dir=path.join(D,run)
    const prefix=path.join(D,'review',run)
    const rows=read(prefix+'-order-'+p+'.json').filter(r=>!r.equal)
    const data=[]
    let errors=0
    for(const r of rows) {
      const file=r.entry+'.json'
      const raw=[path.join(dir,p,file),path.join(dir,'single',p,file)].map(file=>read(file))
      const rec={entry:r.entry,file:r.file}
      try {
        try {
          rec.proof=compareIdentity(...raw.map(x=>JSON.stringify(x)))
          rec.originalOrderAndHashes=true
        } catch {
          rec.proof=compareIdentity(...raw.map(x=>scrub(x).text))
          rec.originalOrderAndHashes=false
        }
      } catch(e) {
        errors++
        rec.error=e.message.slice(0,280)
        if(errors<4)console.log(r.file,rec.error)
      }
      data.push(rec)
    }
    fs.writeFileSync(prefix+'-identity-'+p+'.json',JSON.stringify(data))
    console.log(run,p,rows.length,'including',data.filter(r=>r.originalOrderAndHashes).length,
      'equal before reordering, unexplained',errors)
    if(errors)process.exitCode=1
  }
}
