// Compare the official single-file CLI with every entry of a validated bulk run.
// No fallback CLI substitutions or cache controls. The two commands share a database.
const fs = require('node:fs')
const path = require('node:path')
const assert = require('node:assert/strict')
const zlib = require('node:zlib')
const {createHash} = require('node:crypto')
const {execFile} = require('node:child_process')
const exec = require('node:util').promisify(execFile)
const {digestText} = require('./fingerprint.cjs')
const {D, ROOT} = process.env
const engine=path.join(ROOT,'engine')
const [run,...projects]=process.argv.slice(2)
const base=path.join(D,run)
const load=file=>JSON.parse(fs.readFileSync(file))
const checkRoot=()=> {
  for(const loc of [D,ROOT,process.cwd()]) {
    const stat=fs.statfsSync(loc)
    assert.ok(stat.bavail*stat.bsize>2*1024**3,'disk reserve')
  }
  for(const line of fs.readFileSync(path.join(base,'mapper.sha'),'utf8').trim().split('\n')) {
    const [sha,file]=line.split('  ')
    assert.equal(createHash('sha256').update(fs.readFileSync(path.join(engine,file))).digest('hex'),sha)
  }
}
async function main() {
  const review=path.join(D,'review')
  fs.mkdirSync(review,{recursive:true})
  let differences=0
  for (const p of projects) {
    checkRoot()
    const ref=path.join(base,p)
    const bulk=load(ref+'.hashes.json')
    const db=path.join(D,p+'-build','compile_commands.json')
    const records=load(db)
    const saved=path.join(base,'single',p)
    fs.mkdirSync(saved,{recursive:true})
    const rows=load(path.join(ref,'manifest.json')).results
    assert.equal(rows.length,records.length)
    assert.equal(createHash('sha256').update(fs.readFileSync(db)).digest('hex'),fs.readFileSync(ref+'.db.sha','utf8').split(' ')[0])
    const results=[]
    let ongoing=0
    async function compare() {
      while (ongoing<rows.length) {
        const i=ongoing++
        if (i%20===0) checkRoot()
        const {sourceFile,entryId,output,timings,conversionDiagnostics}=rows[i]
        const file=path.join(saved,output)
        assert.equal(output,entryId+'.json')
        assert.match(entryId,/^[a-f0-9]{64}$/)
        const candidates=records.filter(r=>r.file===sourceFile)
        const args=['--import','tsx','src/main.ts','--language','c-cpp','--dumpAST','--sourcePath',sourceFile,
                    '--compileCommands',db,'--report',file]
        if (candidates.length>1) args.push('--cCompileEntry',entryId)
        await exec(process.execPath,args,{cwd:engine,timeout:240000})
        const text=fs.readFileSync(file,'utf8')
        const actual=digestText(text)
        const tree=JSON.parse(text)
        const dump=tree._meta.compilerDump
        assert.equal(tree.type,'CompileUnit')
        assert.deepEqual(tree._meta.parseErrors,[])
        assert.equal(dump.entryId,entryId)
        assert.equal(dump.sourceFile,sourceFile)
        assert.equal(dump.compilationDatabase,db)
        assert.equal(tree.language,rows[i].language)
        assert.equal(rows[i].diagnostics,0)
        assert.deepEqual(tree._meta.clangBackend.unsupported,conversionDiagnostics)
        const reconstructed=createHash('sha256').update(JSON.stringify(
          [dump.directory,dump.sourceFile,dump.argv])).digest('hex')
        assert.equal(reconstructed, entryId)
        const expected=bulk[entryId].sha256
        const same=actual.sha256===expected
        const rec={entry:entryId,file:path.relative(D,sourceFile),single:actual.sha256,bulk:expected,
                   pch:timings.expandedPchUnits||0,equal:same,diagnostics:tree._meta.clangBackend.unsupported}
        results[i]=rec
        if (!same) {
          const bytes=Buffer.from(text)
          fs.writeFileSync(file+'.zst',zlib.zstdCompressSync(bytes))
          assert.ok(bytes.equals(zlib.zstdDecompressSync(fs.readFileSync(file+'.zst'))))
          console.log('inspect',rec.file,rec.pch)
        }
        fs.unlinkSync(file)
      }
    }
    const concurrency=Number(process.env.SINGLE_JOBS || (fs.existsSync(ref+'.packed.json') ? 1 : 4))
    assert.ok(Number.isInteger(concurrency) && concurrency>0 && concurrency<=4)
    await Promise.all(Array.from({length:concurrency},compare))
    checkRoot()
    const diff=results.filter(r=>!r.equal).length
    differences+=diff
    const pch=results.filter(r=>r.pch>0).length
    assert.equal(results.length,Object.keys(bulk).length)
    assert.equal(new Set(results.map(r=>r.entry)).size,results.length)
    fs.writeFileSync(path.join(review,run+'-single-'+p+'.json'),JSON.stringify({total:results.length,diff,pch,results}))
    console.log(run,p,results.length,'single vs batch',diff,'different,',pch,'cached')
  }
  assert.equal(differences,0)
}
main().catch(e=>{console.error(e);process.exitCode=1})
