// Check the complete dump without using process addresses or volatile timing as evidence.
// Keep nodehash, source positions, order and the equivalence of declaration references.
const fs = require('node:fs')
const path = require('node:path')
const assert = require('node:assert/strict')
const { createHash } = require('node:crypto')
const hash = data => createHash('sha256').update(data).digest('hex')
function digestText(text) {
  const ids = new Map()
  const fixed = text.replace(/"(id|clangDeclarationId|declarationId|declaration|selected|declared|specializationDeclId|clangAutomaticDestructor|inheritedFrom)":"(0x[\da-f]+)"/g,
    (match, key, id) => {
      if (id === '0x0') return match
      if (!ids.has(id)) ids.set(id, ids.size + 1)
      return '"' + key + '":"@' + ids.get(id) + '"'
    }).replace(/"(nativeAttemptMs|fallbackMs|totalMs)":\d+/g, '"$1":0')
  return { sha256:hash(fixed), ids:ids.size, bytes:Buffer.byteLength(text) }
}
module.exports = { digestText }
if (require.main === module) run()

function run() {
  const [round,...projects] = process.argv.slice(2)
  for (const project of projects) {
    const dir = path.join(process.env.D,round,project)
    assert.ok(fs.existsSync(dir+".strict.code"))
    const rows = JSON.parse(fs.readFileSync(path.join(dir,'manifest.json'),'utf8')).results
    const out = {}
    for (const row of rows) {
      assert.equal(row.exitCode,0)
      assert.equal(row.output,row.entryId+'.json')
      assert.ok(!out[row.entryId])
      const filename = path.join(dir,row.output)
      const data = fs.existsSync(filename) ? fs.readFileSync(filename) :
        require('node:zlib').zstdDecompressSync(fs.readFileSync(filename+'.zst'))
      out[row.entryId] = digestText(data.toString('utf8'))
    }
    fs.writeFileSync(dir+'.hashes.json', JSON.stringify(out))
    console.log(round,project,rows.length,hash(JSON.stringify(Object.keys(out).sort().map(id => [id,out[id].sha256]))))
  }
}
