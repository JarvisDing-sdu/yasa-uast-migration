// Check a single post-timing revision against the previously frozen tree.
// First compare complete fingerprints. For changed trees, undo only the
// two documented transformations, and check the remaining tree and diagnostics.
const assert = require('node:assert/strict')
const fs = require('node:fs'), path = require('node:path')
const {digestText} = require('../fingerprint.cjs')
const {read} = require('../order_check.cjs')
const {D} = process.env
const files = new Map()
function site(m) {
  const {sourcefile, start} = m.originalLocation
  if (!files.has(sourcefile)) files.set(sourcefile, fs.readFileSync(sourcefile,'utf8').split('\n'))
  return {file:path.relative(D,sourcefile),line:start.line,code:files.get(sourcefile)[start.line-1].trim()}
}
const trimmed = root => JSON.stringify(root,(key,val)=>key==='nodehash' ? undefined : val)
function compare(old,tree) {
  const source = trimmed(old)
  const events = []
  const counts = {...old._meta.clangBackend.unsupported}
  function decrement(key) {
    assert.ok(counts[key]>0,key)
    if (--counts[key] === 0) delete counts[key]
  }
  function pair(a,b) {
    const m=b._meta
    const prev=a._meta
    if (b.type==='ClassDefinition' && prev?.clangInheritanceGap && !m.clangInheritanceGap) {
      assert.equal(prev.clangInheritanceGap,'unresolved_base')
      assert.equal(m.clangInheritance,'single_nonvirtual')
      assert.equal(m.clangBases.length,1)
      assert.ok(!m.clangBases[0].isVirtual && !a.supers?.length)
      const decl=m.clangBases[0].type.replace(/^(struct|class)\s+/,'')
      const resolved=b.supers[0].name
      assert.equal(b.supers.length,1)
      assert.ok(resolved && !resolved.startsWith('::'))
      assert.equal(decl,'::'+resolved)
      events.push({kind:'global-base',...site(m),name:b.id.name,decl,resolved})
      decrement('cpp_baseclass_semantics')
      delete m.clangInheritance
      m.clangInheritanceGap=prev.clangInheritanceGap
      if ('supers' in a) b.supers=a.supers
      else delete b.supers
    }
    if (b.type==='VariableDeclaration' && m?.clangCatchCopy && !prev?.clangCatchCopy) {
      assert.ok(m.isCatchParam && prev.isCatchParam)
      assert.equal(b.init.type,'NewExpression')
      assert.equal(b.init.arguments.length,1)
      assert.equal(a.init.arguments.length,1)
      const operand=b.init.arguments[0], earlier=a.init.arguments[0]
      assert.equal(earlier.type,'Noop')
      assert.equal(earlier._meta.unhandled.kind,'Clang.OpaqueValueExpr')
      assert.equal(operand.name,'<exception-object>')
      assert.equal(operand.type,'Identifier')
      assert.equal(operand._meta.clang.kind,'OpaqueValueExpr')
      assert.ok(operand._meta.clangSynthetic)
      assert.equal(operand._meta.clangExceptionObject.declarationId,b.id._meta.clangDeclarationId)
      const origin=site(operand._meta)
      assert.match(origin.code,/\bcatch\s*\(/)
      assert.ok(m.clangCatchCopy.constructorType)
      events.push({kind:'catch-copy',...origin,object:operand._meta.clang.type,ctor:m.clangCatchCopy.constructorType})
      decrement('OpaqueValueExpr')
      counts.catch_copy_semantics=(counts.catch_copy_semantics||0)+1
      delete m.clangCatchCopy
      delete operand._meta.clangSynthetic
      delete operand._meta.clangExceptionObject
      operand._meta.unhandled={kind:'Clang.OpaqueValueExpr'}
      operand.type='Noop'
      delete operand.name
    }
    for (const key in b) if (key!=='_meta' && key!=='loc' && b[key] && typeof b[key]==='object' &&
          a[key] && typeof a[key]==='object') pair(a[key],b[key])
  }
  pair(old,tree)
  assert.deepEqual(counts,tree._meta.clangBackend.unsupported)
  tree._meta.clangBackend.unsupported=old._meta.clangBackend.unsupported
  const current = trimmed(tree)
  const before=digestText(source).sha256, after=digestText(current).sha256
  const proof={before,after,events}
  if(before!==after) proof.additionalIdentity=require('../identity_check.cjs').compareIdentity(source,current)
  return proof
}
const [revision,...projects] = process.argv.slice(2)
assert.ok(projects.length)
for(const p of projects) {
  const base=path.join(D,['opus','benchmark','poco'].includes(p)?'heldout':'candidate',p)
  const now=path.join(D,revision,p)
  const a=read(base+'.hashes.json'),b=read(now+'.hashes.json')
  assert.deepEqual(Object.keys(a).sort(),Object.keys(b).sort())
  const reviewed=[]
  const rows=read(path.join(now,'manifest.json')).results
  for (const r of rows) {
    const entry=r.entryId
    if(a[entry].sha256===b[entry].sha256) continue
    try {
      reviewed.push({entry,...compare(read(path.join(base,r.output)),read(path.join(now,r.output)))})
    } catch (err) {
      console.error('Unexplained',p,r.sourceFile)
      throw err
    }
  }
  const output={total:rows.length,exact:rows.length-reviewed.length,reviewed}
  console.log(p,rows.length,'units',reviewed.length,'different',reviewed.reduce((s,n)=>s+n.events.length,0),'sites including repeats')
  fs.writeFileSync(path.join(D,'review',revision+'-edits-'+p+'.json'),JSON.stringify(output))
}
