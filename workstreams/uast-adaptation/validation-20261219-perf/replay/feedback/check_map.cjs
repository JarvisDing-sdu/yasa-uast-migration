// The fixture's independent expectations intentionally live outside the engine.
const {D}=process.env
const fs=require('node:fs'),assert=require('node:assert/strict'),hash=x=>require('node:crypto').createHash('sha256').update(x).digest('hex')
const {batch,site,walk,bump}=require('./changed.cjs')
const [run='mapkeys',base='mapbase']=process.argv.slice(2)
const files=['glslang/glslang/MachineIndependent/Versions.cpp','glslang/glslang/HLSL/hlslParseHelper.cpp']
const header='glslang/glslang/MachineIndependent/Versions.h'
const digests={}
function read(file){
  const text=fs.readFileSync(D+'/'+file,'utf8')
  digests[file]=hash(text)
  return text
}
const enums={EBhDisable:4,EBhDisablePartial:5,EBhEnable:2}
const source=read(header)
assert.match(source,/EBhMissing\s*=\s*0\s*,\s*EBhRequire\s*,\s*EBhEnable\s*,\s*EBhWarn\s*,\s*EBhDisable\s*,\s*EBhDisablePartial\b/)
const constants=new Map(Array.from(source.matchAll(/const\s+char\s*\*\s*const\s+(\w+)\s*=\s*"([^"\\]*)"/g), m=>[m[1],m[2]]))
const old=batch(base,'glslang'),current=batch(run,'glslang')
const proof={before:base,after:run,inputs:digests,units:current.rows.size,entries:{},counts:{}}
assert.deepEqual([...current.rows.keys()].sort(),[...old.rows.keys()].sort())
for(const file of files) {
  const matches=new Map()
  for(const [i,text] of read(file).split('\n').entries()) {
    const match=/^\s*extensionBehavior\[(\w+)\]\s*=\s*(\w+)\s*;/.exec(text)
    if (!match)continue
    assert.ok(constants.has(match[1])&&match[2] in enums)
    matches.set(i+1,{key:constants.get(match[1]),name:match[1],right:enums[match[2]]})
  }
  assert.equal(matches.size,file===files[0]?189:1)
  const ids=[...current.rows.keys()].filter(k=>current.rows.get(k).sourceFile===D+'/'+file)
  assert.equal(ids.length,1)
  const id=ids[0]
  const record=proof.entries[id]={file,before:old.sums[id].sha256,after:current.sums[id].sha256,events:[]}
  for(const stage of [old,current]){
    const seen=new Set(),root=stage.read(id)
    walk(root,n=>{
      if(n.type!=='AssignmentExpression'||site(n)[0]!==file||!matches.has(site(n)[1]))return
      const line=site(n)[1],expected=matches.get(line)
      assert.equal(n.operator,'=')
      assert.ok(!seen.has(line))
      seen.add(line)
      const call=n.left,receiver=call.callee.object||call.arguments[0]
      assert.equal(call.type,'CallExpression')
      assert.equal(call.callee.property?.name||call.callee.name,'operator[]')
      assert.equal(receiver.object.type,'ThisExpression')
      assert.equal(receiver.property.name,'extensionBehavior')
      const arg=call.arguments.at(-1)
      assert.equal(arg.type,'NewExpression')
      assert.equal(arg.arguments.length,2)
      assert.equal(arg.arguments[0].type,'Identifier')
      assert.equal(arg.arguments[0].name,expected.name)
      assert.ok(arg.arguments[0]._meta.clangDeclarationId)
      assert.equal(n.right.type,'Literal')
      assert.equal(n.right.value,expected.right)
      if(stage===old){
         assert.equal(call._meta.clangIndexedReference,undefined)
         assert.equal(call.arguments.length,2)
      }else{
         assert.equal(call.callee.object,receiver)
         assert.equal(call.arguments.length,1)
         assert.equal(call._meta.clangStdSubscript,'map')
         assert.equal(call._meta.clangIndexedReference,'<std::map.elements>')
         assert.equal(call._meta.clangStringKey,expected.key)
         record.events.push({line,...expected})
         bump(proof.counts,expected.right)
      }
    })
    assert.equal(seen.size,matches.size)
  }
  console.log(file,record.events.length)
}
assert.deepEqual(proof.counts,{'4':188,'5':1,'2':1})
fs.writeFileSync(D+'/review/'+run+'-map.json',JSON.stringify(proof)+'\n',{flag:'wx'})
