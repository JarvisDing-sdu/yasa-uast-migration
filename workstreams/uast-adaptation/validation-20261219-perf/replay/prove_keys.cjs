// Reverse the documented receiver change in memory. Independently check each
// written key against its source line, including occurrences in multiple TUs.
const fs = require('node:fs')
const path = require('node:path')
const assert = require('node:assert/strict')
const { digestText } = require('./fingerprint.cjs')
const base = process.env.D
const load = f => JSON.parse(fs.readFileSync(f, 'utf8'))
const traces = {}
function check(project) {
  const [oldDir, newDir] = ['dev0', 'dev1'].map(d => path.join(base, d, project))
  const old = load(oldDir + '.hashes.json'), current = load(newDir + '.hashes.json')
  const changed = Object.keys(old).filter(id => old[id].sha256 !== current[id].sha256)
  assert.deepEqual(Object.keys(current).sort(), Object.keys(old).sort())
  const writes = {}, calls = [], digests = {}
  const source = new Map()
  for (const id of changed) {
    let restored = 0
    const doc = load(path.join(newDir, id + '.json'))
    const original = load(path.join(oldDir, id + '.json'))
    const originalN = original._meta.clangBackend.unsupported.assignment_location_semantics || 0
    const remaining = doc._meta.clangBackend.unsupported.assignment_location_semantics || 0
    const compact = (t, reverse) => JSON.stringify(t, function (prop, node) {
      if (prop === 'nodehash') return undefined
      const meta = node?._meta
      if (!reverse || !meta || !['map', 'unordered_map'].includes(meta.clangStdSubscript)) return node
      assert.equal(node.type, 'CallExpression')
      const write = this?.type === 'AssignmentExpression' && prop === 'left'
      const callee = node.callee
      assert.equal(callee.type, 'MemberAccess')
      assert.equal(callee.computed, false)
      assert.equal(callee.property.name, 'operator[]')
      assert.ok(callee.property._meta.clangDeclarationId)
      assert.equal(node.arguments.length, 1)
      assert.equal(meta.clangIndexedReference, '<std::' + meta.clangStdSubscript + '.elements>')
      const {sourcefile, start} = meta.originalLocation
      if (!source.has(sourcefile)) source.set(sourcefile, fs.readFileSync(sourcefile, 'utf8').split('\n'))
      const code = source.get(sourcefile)[start.line-1].trim()
      const site = path.relative(base, sourcefile) + '#' + start.line
      const key = meta.clangStringKey
      if (key !== undefined) {
        assert.equal(callee.object.property.name,'known_attributes_')
        const expected = /^known_attributes_\["([^"]+)"\]\s*=\s*true;/.exec(code)
        assert.ok(expected, code)
        assert.equal(key, expected[1])
        assert.equal(node.arguments[0].arguments[0].value, key)
      } else {
        assert.equal(project,'spatial')
        assert.equal(callee.object.name,'nodesInLevel')
        const idx = node.arguments[0]
        assert.ok(code.includes('nodesInLevel['))
        if (write) {
          assert.equal(idx.property.name,'m_level')
          assert.ok(code.startsWith('nodesInLevel[tmpEntry.m_pNode->m_level] ='))
        }
      }
      if (write) {
        restored++
        writes[site] = (writes[site] || 0) + 1
      }
      calls.push({id, site, key, write})
      node.arguments.unshift(callee.object)
      node.callee = callee.property
      delete meta.clangStdSubscript
      delete meta.clangStringKey
      delete meta.clangIndexedReference
      return node
    })
    doc._meta.clangBackend.unsupported = original._meta.clangBackend.unsupported
    const a = digestText(compact(original, false)), b = digestText(compact(doc, true))
    assert.equal(restored, originalN-remaining)
    assert.equal(a.sha256, b.sha256, id + ' beyond receiver and key changes')
    digests[id] = b.sha256
  }
  traces[project] = { changed:changed.length, total:Object.keys(old).length, writes, calls, digests }
  console.log(project, changed.length, 'changed trees,', Object.keys(writes).length,'distinct written sites,',calls.length,'all mapped accesses')
}
for (const project of ['webp','spatial','flatbuffers']) check(project)
assert.equal(traces.webp.changed, 0)
assert.equal(Object.keys(traces.spatial.writes).length, 2)
assert.equal(Object.keys(traces.flatbuffers.writes).length, 27)
assert.ok(Object.values(traces.flatbuffers.writes).every(f => f === 24))
fs.writeFileSync(path.join(base,'dev1','mapped.json'),JSON.stringify(traces))
