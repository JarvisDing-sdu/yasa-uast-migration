// Internal handoff measurement only. End-to-end timings use the official CLI.
const path=require('node:path')
const fs=require('node:fs')
const assert=require('node:assert/strict')
const {createHash}=require('node:crypto')
const {digestText}=require('./fingerprint.cjs')
const {D}=process.env
const src=path.resolve('src')
const core=path.join(src,'engine/parser/c-family')
const {readCompilationDatabase}=require(path.join(core,'compilation-database.ts'))
const {selectBuildContexts}=require(path.join(core,'build-selection.ts'))
const {preprocessUnit}=require(path.join(core,'compiler-preprocess.ts'))
const {convertCompilerTree}=require(path.join(core,'c-family-ast-builder.ts'))
const {compilerSession}=require(path.join(src,'interface/c-family-compiler.ts'))
const hash=file=>createHash('sha256').update(fs.readFileSync(file)).digest('hex')
const samples={haru:'/src/hpdf_page_operator.c',webp:'/src/enc/picture_enc.c',recast:'/Recast/Source/RecastRegion.cpp',
  geographic:'/src/DAuxLatitude.cpp',zxing:'/core/src/Barcode.cpp',flatbuffers:'/src/idl_parser.cpp',bullet:'/btMiniSDF.cpp'}
const label=process.argv[2]
async function measure(context,purpose) {
  const session=compilerSession('required')
  const dir=fs.mkdtempSync(path.join(D,'transfer-'))
  try {
    let ast
    const unit=await preprocessUnit(context,dir,undefined,undefined,async (prepared,raw,root)=>{
      ast=await convertCompilerTree(prepared,raw,root,'<preprocessed:'+context.sourceFile+'>')
    },undefined,session,undefined,purpose)
    assert.equal(unit.status,'prepared',JSON.stringify(unit.diagnostics))
    assert.equal(ast.type,'CompileUnit')
    const file=name=>path.join(unit.directory,'native',name)
    const sizes=Object.fromEntries(['tree','metadata','constants'].map(k=>[k,fs.statSync(file(k+'.json')).size]))
    const fingerprint=digestText(JSON.stringify(ast)).sha256
    const result={fingerprint,helper:hash(session.helper),sizes,entry:context.entryId,
       declarations:unit.metadata.declarations.length,references:unit.metadata.references.length,
       unsupported:unit.metadata.unsupported.length,dump:unit.timings.dumpMetadataUnits||0,ms:unit.timings.nativeExtractMs}
    if (process.env.SAVE_INPUTS) {
      const target=path.join(D,'inputs',context.entryId)
      if(!fs.existsSync(target)) {
        fs.mkdirSync(target,{recursive:true})
        for(const f of ['context.json','native-models.txt','native.argv.json','source-map.json',context.language==='cpp'?'unit.ii':'unit.i'])
          fs.copyFileSync(path.join(unit.directory,f),path.join(target,f))
      }
    }
    fs.rmSync(dir,{recursive:true})
    return result
  } finally { await session.close() }
}
async function main() {
  const observations=path.join(D,'observation')
  fs.mkdirSync(observations,{recursive:true})
  const out={}
  for(const [p,suffix] of Object.entries(samples)) {
    const rows=await readCompilationDatabase(path.join(D,p+'-build/compile_commands.json'))
    const targets=rows.filter(r=>r.sourceFile.endsWith(suffix))
    assert.equal(targets.length,1)
    const [context]=selectBuildContexts(targets,{version:1,profileId:'single-ast-export',
       units:[{entryId:targets[0].entryId,domainId:'single-ast-export'}]})
    const analysis=await measure(context,'analysis'), dump=await measure(context,'dump')
    assert.equal(analysis.fingerprint,dump.fingerprint,p)
    assert.equal(analysis.dump,0)
    assert.equal(dump.dump,1)
    out[p]={suffix,analysis,dump}
    console.log(p,analysis.sizes.tree,analysis.sizes.metadata,dump.sizes.metadata,analysis.ms,dump.ms)
    fs.writeFileSync(path.join(observations,label+'-transfer.json'),JSON.stringify(out,null,2)+'\n')
  }
}
main().catch(e=>{console.error(e);process.exitCode=1})
