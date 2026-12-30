// Count source defaults once per primary/instantiated builder, not once for each
// specialization sharing the UAST's template-parameter metadata.
const fs=require('node:fs')
const path=require('node:path')
const assert=require('node:assert/strict')
const {read}=require('./order_check.cjs')
const {D}=process.env
const header=path.join(D,'flatbuffers/include/flatbuffers')
const file=path.join(header,'flatbuffer_builder.h')
const lines=fs.readFileSync(file,'utf8').split('\n')
const expected=lines.flatMap((text,i)=>{
  const m=/template\s*<typename(?:\.\.\.)?>\s*class\s+(\w+)\s*=\s*(\w+)/.exec(text)
  return m?[{line:i+1,variable:m[1],name:m[2]}]:[]
})
assert.equal(expected.length,20)
const primary={Offset:['CXXRecordDecl','buffer.h',28],Vector:['CXXRecordDecl','vector.h',148],Vector64:['TypeAliasDecl','vector.h',304]}
for(const [name,[kind,file,line]] of Object.entries(primary)){
  const statement=fs.readFileSync(path.join(header,file),'utf8').split('\n')[line-1]
  assert.ok(statement.includes((kind==='TypeAliasDecl'?'using ':name==='Vector'?'class ':'struct ')+name))
}
function proof(doc) {
  const labels=new Map()
  const instances={}
  let occurrences=0
  for(const n of doc.body) {
    const m=n._meta
    if (!m?.clang?.id) continue
    const source=m.originalLocation
    const name=m.clangTemplate?.name
    const def=Object.hasOwn(primary,name)&&primary[name]
    if(def && source && source.sourcefile===path.join(header,def[1]) && source.start.line===def[2] && m.clang.kind===def[0]){
      assert.equal(n.id?.name??m.typedef?.name,name)
      labels.set(m.clang.id,name)
    }
    if(n.type!=='ClassDefinition'||m.clangTemplate?.name!=='FlatBufferBuilderImpl') continue
    const defaults=new Set()
    for(const method of n.body) {
      const meta=method._meta
      for(const p of meta?.clangTemplate?.parameters||[]) {
        const arg=p.defaultArgument
        if(p.kind!=='TemplateTemplateParmDecl'||!arg)continue
        const target=arg.target
        assert.ok(target)
        assert.equal(meta.originalLocation.sourcefile,file)
        const link=labels.get(target.declarationId)
        assert.ok(link && arg.spelling===link)
        assert.equal(target.kind,primary[link][0])
        assert.equal(target.qualifiedName,'flatbuffers::'+link)
        const line=meta.originalLocation.start.line
        const latest=expected.findLast(x=>x.line<line&&x.variable===p.name)
        assert.ok(latest && line-latest.line<=4 && latest.name===link)
        defaults.add(latest.line)
        occurrences++
      }
    }
    if(defaults.size) {
      const actual=Array.from(defaults).sort((x,y)=>x-y)
      assert.deepEqual(actual,expected.map(x=>x.line))
      assert.ok(!Object.hasOwn(instances,n.id.name))
      instances[n.id.name]=actual
    }
  }
  return {sites:Object.values(instances).reduce((sum,x)=>sum+x.length,0),instances,occurrences}
}
module.exports={proof}
if(require.main===module) {
  const run=process.argv[2]||'default'
  const dir=path.join(D,run,'flatbuffers')
  const orig=read(path.join(D,'dev0/flatbuffers/manifest.json')).results
  const results=[]
  let sites=0,linked=0
  for(const r of read(path.join(dir,'manifest.json')).results) {
    const old=orig.find(v=>v.entryId===r.entryId).conversionDiagnostics.template_default_binding||0
    const count=proof(read(path.join(dir,r.output)))
    assert.equal(count.sites,old)
    assert.equal(r.conversionDiagnostics.template_default_binding,undefined)
    sites+=count.sites
    linked+=count.occurrences
    results.push({entry:r.entryId,file:path.relative(D,r.sourceFile),...count})
  }
  assert.equal(sites,1620)
  assert.equal(results.length,37)
  assert.equal(results.filter(r=>r.sites===60).length,27)
  const report=path.join(D,'review',run+'-defaults.json')
  fs.mkdirSync(path.dirname(report),{recursive:true})
  fs.writeFileSync(report,JSON.stringify({expected,primary,sites,linked,results}))
  console.log(run,results.length,'files,',sites,'source-context default bindings,',linked,'copies of parameter metadata checked')
}
