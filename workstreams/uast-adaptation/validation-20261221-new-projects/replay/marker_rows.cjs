// Replay the existing frontend's line mapping, using an original CMake command.
// No AST rewriting. Collect contiguous project-header intervals and their flags.
const fs = require('node:fs')
const path = require('node:path')
const { createHash } = require('node:crypto')
const { execFileSync } = require('node:child_process')
const assert = require('node:assert/strict')
const source = path.resolve('src/engine/parser/c-family')
const { decodeLineMarkers, normalizeMarkerPaths } = require(path.join(source,'source-map.ts'))
const { alignHeaderOffsets } = require(path.join(source,'expanded-preamble.ts'))
const { compilerArguments, dependencyFiles } = require(path.join(source,'compiler-preprocess.ts'))
const sha = data => createHash('sha256').update(data).digest('hex')
const { root, headers, units, temp } = JSON.parse(fs.readFileSync(0,'utf8'))
const deps = path.join(temp,'dependencies.d')
const before = path.join(temp,'before.d')
const files = new Map(Object.entries(headers).map(([p,digest]) => [path.resolve(root,p),digest]))
const cached = new Map()
function read(file) {
  if (!files.has(file)) return
  if (!cached.has(file)) {
    const bytes = fs.readFileSync(file)
    assert.equal(sha(bytes),files.get(file))
    cached.set(file,bytes)
  }
  return cached.get(file)
}
for (const unit of units) {
  const { entryId, directory, sourceFile, argv, language } = unit
  const args = [...compilerArguments(unit),'-x',language==='cpp'?'c++':'c']
  const options = {cwd:directory, timeout:150000, maxBuffer:96*1024*1024, stdio:['ignore','pipe','pipe']}
  execFileSync(argv[0],[...args,'-M','-MF',before,'-MT','yasa',sourceFile],options)
  const bytes = execFileSync(argv[0],[...args,'-E','-MD','-MF',deps,'-MT','yasa',sourceFile],options)
  const snapshot = new Set(dependencyFiles(fs.readFileSync(before,'utf8'),directory))
  const after = new Set(dependencyFiles(fs.readFileSync(deps,'utf8'),directory))
  assert.deepEqual(snapshot,after)
  const raw = alignHeaderOffsets(normalizeMarkerPaths(bytes.toString('utf8')))
  const {sourceMap} = decodeLineMarkers(raw,directory,
    {file:sourceFile,bytes:fs.readFileSync(sourceFile)},
    {has:file=>snapshot.has(file),read:file=>snapshot.has(file)?read(file):undefined})
  const rows = []
  for (const {origin,generatedStartLine:a,generatedEndLine:b} of sourceMap) {
    if (a>b || origin.physicalFile!==origin.file || !files.has(origin.file)) continue
    assert(snapshot.has(origin.file))
    const status=origin.system?'system':origin.systemDiagnostics?'local-warning':'local'
    rows.push([path.relative(root,origin.file),origin.line,origin.line+b-a,status])
  }
  process.stdout.write(JSON.stringify({entryId,args,expanded:sha(bytes),intervals:rows})+'\n')
}
