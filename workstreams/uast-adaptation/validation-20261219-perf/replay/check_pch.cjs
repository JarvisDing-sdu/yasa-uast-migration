// The pair runs use different database paths. The Python runner already verified
// each database path, entry ID and argv before this cross-order comparison.
const fs = require('node:fs')
const assert = require('node:assert/strict')
const path = require('node:path')
const { digestText } = require('./fingerprint.cjs')
const dir = path.join(process.env.D,'pch')
const read = file => JSON.parse(fs.readFileSync(file))
const report = {}
for (const label of process.argv.slice(2)) {
  const root = path.join(dir,label)
  for (const {entry, name, cached, round} of read(path.join(root,'results.json'))) {
    const tree = read(path.join(root,String(round),entry+'.json'))
    assert.equal(tree._meta.compilerDump.entryId,entry)
    tree._meta.compilerDump.compilationDatabase = '<verified-database>'
    const bucket = ((report[name] ??= {})[label] ??= {})
    assert.equal(bucket[cached],undefined)
    bucket[cached] = digestText(JSON.stringify(tree)).sha256
  }
}
assert.equal(Object.keys(report).length,2)
for (const [source, variants] of Object.entries(report)) {
  for (const [label, hashes] of Object.entries(variants)) {
    assert.equal(Object.keys(hashes).length,2)
    console.log(source,label,hashes[0]===hashes[1] ? 'same' : 'different')
    if (!['base','fast'].includes(label)) assert.equal(hashes[0],hashes[1])
  }
  if (variants.base && variants.fast) assert.deepEqual(variants.base,variants.fast)
}
fs.writeFileSync(path.join(dir,'proof.json'),JSON.stringify(report))
