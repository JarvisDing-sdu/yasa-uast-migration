// Validate outside the timed section. Compare against the same implementation's
// previously checked run. Never count order-only differences as exact equality.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { digestText } = require('./fingerprint.cjs')
const { read, scrub, integerIdentity } = require('./order_check.cjs')
const [folder, reference, edition, inputs] = process.argv.slice(2)
const load = file => JSON.parse(fs.readFileSync(file, 'utf8'))
const m = load(path.join(folder,'manifest.json'))
const lines = load(inputs)
const baseline = load(path.join(reference,'manifest.json'))
const hashes = load(reference+'.hashes.json')
const expected = new Map(baseline.results.map(r=>[r.entryId,r]))
const records = {}
const totals = {}
assert.equal(m.language,'c-cpp')
assert.equal(m.astBackend,'clang')
assert.equal(m.total,Object.keys(lines).length)
assert.equal(m.total,m.results.length)
assert.equal(m.completed,m.total)
assert.equal(expected.size,m.total)
assert.equal(m.compilationDatabase,baseline.compilationDatabase)
assert.equal(m.sourcePath,baseline.sourcePath)
for(const row of m.results) {
  const id=row.entryId
  const prev=expected.get(id)
  assert.match(id,/^[0-9a-f]{64}$/)
  assert.ok(prev && !records[id])
  assert.equal(row.sourceFile,lines[id].file)
  assert.equal(row.language,prev.language)
  assert.equal(row.output,id+'.json')
  assert.equal(row.exitCode,0)
  assert.equal(row.diagnostics,0)
  assert.equal(row.frontend.actual,'native')
  assert.equal(row.frontend.requested,'auto')
  assert.equal(row.status,prev.status)
  assert.deepEqual(row.conversionDiagnostics,prev.conversionDiagnostics)
  const text=fs.readFileSync(path.join(folder,row.output),'utf8')
  const actual=digestText(text)
  const t=JSON.parse(text)
  assert.equal(t.type,'CompileUnit')
  assert.equal(t.language,row.language)
  assert.deepEqual(t._meta.parseErrors,[])
  assert.deepEqual(t._meta.clangBackend.unsupported,row.conversionDiagnostics)
  const input=t._meta.compilerDump
  assert.equal(input.sourceFile,row.sourceFile)
  assert.equal(input.compilationDatabase,m.compilationDatabase)
  assert.equal(input.entryId,id)
  assert.equal(input.directory,lines[id].directory)
  assert.deepEqual(input.argv,lines[id].argv)
  assert.equal(row.timings.dumpMetadataUnits||0,edition==='candidate'?1:0)
  const result = {sha256:actual.sha256, bytes:actual.bytes, pch:row.timings.expandedPchUnits||0,
                  exact:actual.sha256===hashes[id].sha256}
  if(!result.exact) {
    const a=scrub(read(path.join(reference,row.output)))
    const b=scrub(t)
    result.ordered=[a,b].map(v=>digestText(v.text).sha256)
    result.stats=[a.stats,b.stats]
    if(result.ordered[0]!==result.ordered[1]) {
      const values=[a,b].map(v=>integerIdentity(v.text))
      result.integers=values.map(v=>v.count)
      result.separateIDs=values.map(v=>digestText(v.text).sha256)
      if(result.separateIDs[0]!==result.separateIDs[1]) {
        const {compareIdentity} = require('./identity_check.cjs')
        try {
          result.additionalIdentity=compareIdentity(a.text,b.text)
        } catch (error) {
          throw new Error(row.sourceFile + ' has unverified differences', {cause:error})
        }
      }
    }
  }
  records[id]=result
  for(const [key,val] of Object.entries(row.timings)) totals[key]=(totals[key]||0)+val
}
assert.equal(Object.keys(records).length,expected.size)
process.stdout.write(JSON.stringify({records, totals, count:expected.size,
  partial:m.results.filter(r=>r.status==='partial_conversion').length,
  diagnostics:m.results.reduce((a,r)=>a+Object.values(r.conversionDiagnostics).reduce((s,v)=>s+v,0),0),
  different:Object.values(records).filter(r=>!r.exact).length}))
