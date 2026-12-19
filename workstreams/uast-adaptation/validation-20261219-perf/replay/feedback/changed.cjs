// Only compare entries from identical compile_commands with verified archived fingerprints.
const fs = require('node:fs'), path = require('node:path'), zlib = require('node:zlib')
const assert = require('node:assert/strict'), hash = data => require('node:crypto').createHash('sha256').update(data).digest('hex')
const {digestText} = require('../fingerprint.cjs')
const {D} = process.env
const load = f => JSON.parse(fs.readFileSync(f))
function batch(label,p) {
  const dir=path.join(D,label,p)
  const rows=new Map(load(path.join(dir,'manifest.json')).results.map(r=>[r.entryId,r]))
  const sums=load(dir+'.hashes.json')
  const packed=fs.existsSync(dir+'.packed.json')?load(dir+'.packed.json'):null
  assert.equal(rows.size,Object.keys(sums).length)
  function read(id) {
    const row=rows.get(id)
    assert.equal(row.exitCode,0)
    assert.equal(row.output,id+'.json')
    const f=path.join(dir,row.output)
    const raw=fs.existsSync(f)?fs.readFileSync(f):zlib.zstdDecompressSync(fs.readFileSync(f+'.zst'))
    const text=raw.toString('utf8')
    assert.deepEqual(digestText(text),sums[id])
    if (packed) assert.equal(hash(raw),packed[id].sha256)
    return JSON.parse(text)
  }
  return {rows,sums,read}
}
const identity = n => n.id?.name || n.callee?.property?.name || n.callee?.name || ''
const compareId = x => path.relative(D,x)
function site(n) {
  const l=n._meta?.originalLocation || n.loc || {}
  return [l.sourcefile ? compareId(l.sourcefile) : '', l.start?.line,l.start?.column,l.end?.line,l.end?.column]
}
function walk(n,fn,k='') {
  if(!n||typeof n!=='object') return
  if (Array.isArray(n)) {for(const v of n) walk(v,fn,k); return}
  if (n.type) fn(n,k)
  for(const name in n) if(!['_meta','loc','parent'].includes(name)) walk(n[name],fn,name)
}
function bump(c,k,n=1){c[k]=(c[k]||0)+n}
function compare(before,after,p,check){
  const a=batch(before,p),b=batch(after,p)
  assert.deepEqual([...a.rows.keys()].sort(),[...b.rows.keys()].sort())
  const result={before,after,project:p,units:a.rows.size,changes:{}}
  for (const [key,x] of b.rows) {
    const l=a.sums[key].sha256,r=b.sums[key].sha256
    assert.equal(a.rows.get(key).sourceFile,x.sourceFile)
    if(l===r)continue
    result.changes[key]={file:compareId(x.sourceFile),from:l,to:r,...check(a.read(key),b.read(key),x)}
  }
  return result
}
module.exports={load,identity,site,walk,bump,compare,batch}
