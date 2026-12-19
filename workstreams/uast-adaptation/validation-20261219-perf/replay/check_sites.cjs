// Re-run specific files through the single-file CLI and compare the entire root.
const fs = require('node:fs')
const path = require('node:path')
const assert = require('node:assert/strict')
const { execFileSync } = require('node:child_process')
const {digestText} = require('./fingerprint.cjs')
const { D, ROOT } = process.env
const run = process.argv[2] || 'final'
const cases = [
  ['bullet','/btMiniSDF.cpp'], ['geographic','/DAuxLatitude.cpp'], ['recast','/RecastRegion.cpp'],
  ['zxing','/PDFBarcodeValue.cpp'], ['spatial','/rtree/RTree.cc'], ['spatial','/tprtree/TPRTree.cc'],
  ['flatbuffers','/idl_parser.cpp']
]
const results=[]
const review = path.join(D, 'review')
fs.mkdirSync(review, {recursive:true})
for (const [p, suffix] of cases) {
  if (process.argv.length > 3 && !process.argv.slice(3).includes(p)) continue
  const folder = path.join(D,run,p)
  const rows = JSON.parse(fs.readFileSync(path.join(folder,'manifest.json'))).results.filter(r=>r.sourceFile.endsWith(suffix))
  assert.equal(rows.length,1)
  const r = rows[0]
  const output = path.join(D,run,p+'.site.'+r.output)
  const db = path.join(D,p+'-build','compile_commands.json')
  if (!fs.existsSync(output))
    execFileSync('node',['--import','tsx','src/main.ts','--language','c-cpp','--dumpAST','--sourcePath',r.sourceFile,
      '--compileCommands',db,'--report',output],{cwd:path.join(ROOT,'engine'),stdio:'inherit'})
  const text = fs.readFileSync(output,'utf8')
  const expected = JSON.parse(fs.readFileSync(folder+'.hashes.json'))[r.entryId]
  const actual = digestText(text)
  const info = JSON.parse(text)
  assert.equal(info.type,'CompileUnit')
  assert.equal(info._meta.compilerDump.entryId,r.entryId)
  assert.deepEqual(info._meta.clangBackend.unsupported,r.conversionDiagnostics || {})
  const equal = actual.sha256===expected.sha256
  const capture = {file:path.relative(D,r.sourceFile),entry:r.entryId,equal,bulk:expected.sha256,single:actual.sha256,
    pch:r.timings.expandedPchUnits||0}
  console.log(capture.file,equal,capture.pch)
  results.push(capture)
}
fs.writeFileSync(path.join(review,run+'-sites.json'),JSON.stringify(results,null,2)+'\n')
assert.ok(results.every(r=>r.equal))
