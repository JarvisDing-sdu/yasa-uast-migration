// Check the header's inheritance and constructor selection in every inclusion.
const { D } = process.env
const fs = require('node:fs'), assert = require('node:assert/strict')
const { batch, site, walk, identity } = require('./changed.cjs')
const hash = value => require('node:crypto').createHash('sha256').update(value).digest('hex')
const [last='hidden'] = process.argv.slice(2)
const phases = ['mapkeys', 'override', last]
const files = ['intermediate.h', 'BaseTypes.h'].map(f => 'glslang/glslang/Include/'+f)
const inputs = {}
const [source, types] = files.map(file => {
  const s = fs.readFileSync(D+'/'+file, 'utf8')
  inputs[file] = hash(s)
  return s
})
assert.match(types, /enum TBasicType\s*\{\s*EbtVoid,\s*EbtFloat,/)
const classes = ['TIntermNode', 'TIntermTyped', 'TIntermOperator', 'TIntermBinary']
const names = classes.map((c,i) => i === 0 ? c : 'glslang::'+c)
const methods = ['operator=', 'getCompleteString']
const decls = [
  [1045, 'TIntermTyped(const TType& t)', 1, 993],
  [1046, 'TIntermTyped(TBasicType basicType)', 1, 993],
  [1491, 'TIntermOperator(TOperator o) : TIntermTyped(EbtFloat)', 2, 1046, 1],
  [1492, 'TIntermOperator(TOperator o, TType& t) : TIntermTyped(t)', 2, 1045, 't'],
  [1507, 'TIntermBinary(TOperator o) : TIntermOperator(o)', 3, 1491, 'o']
]
const lines = source.split('\n')
for (let i=1; i<classes.length; i++) assert.ok(source.includes('class '+classes[i]+' : public '+classes[i-1]+' {'))
for (const [line, want] of decls) assert.ok(lines[line-1].includes(want))
const proof = { phases, inputs, versions:{}, classes:names, constructors:decls }
let expected
for (const run of phases) {
  const data=batch(run,'glslang')
  const all = [...data.rows.keys()].sort()
  assert.equal(all.length,48)
  const units=proof.versions[run]={}
  for(const id of all) {
    const records = new Map()
    walk(data.read(id), n => {
      const name = identity(n)
      if(n.type !== 'ClassDefinition'||!classes.includes(name)||site(n)[0]!==files[0])return
      assert.ok(!records.has(name))
      records.set(name,n)
    })
    if(!records.size)continue
    assert.equal(records.size,4)
    const entry = units[id] = {digest:data.sums[id].sha256, edges:[], methods:[], ctors:[], gaps:[]}
    const byLine=new Map()
    for (const [i,c] of classes.entries()) {
      const record=records.get(c)
      for(const f of record.body.filter(f=>f.type==='FunctionDefinition')) {
        if (f._meta?.isConstructor) byLine.set(site(f)[1],f)
        if (identity(f)!=='getAsTyped')continue
        assert.ok(i===0||i===1)
        assert.equal(f._meta.clangVirtual.dispatch,'dynamic')
        const line=site(f)[1]
        const isConst=[1010,1048].includes(line)
        assert.equal(f._meta.clang.type,(isConst?'const ':'')+(i?'':'glslang::')+'TIntermTyped *()'+(isConst?' const':''))
        entry.methods.push([line,f._meta.clang.mangledName])
      }
      if (!i)continue
      if (run!==last) {
        assert.deepEqual(record.supers,[])
        entry.gaps.push(record._meta.clangInheritanceGap)
        continue
      }
      assert.deepEqual(record.supers.map(n=>n.name),[names[i-1]])
      assert.equal(record._meta.clangInheritance,'single_nonvirtual')
      if(i<=2) {
        const [info]=record._meta.clangHiddenMethods
        assert.equal(info.name,methods[i-1])
        assert.ok(info.inherited&&info.declared&&info.inherited!==info.declared)
      }
      entry.edges.push([names[i],names[i-1]])
    }
    assert.deepEqual(entry.methods.map(x=>x[0]).sort((a,b)=>a-b),[997,1010,1047,1048])
    if (run!==last) {
      assert.deepEqual(entry.gaps,['hidden_member','unresolved_base','unresolved_base'])
      continue
    }
    for (const [line,,i,target,arg] of decls) {
      const calls=[]
      walk(byLine.get(line),n=>{
        if(n.type==='CallExpression' && n.callee?._meta?.clangBaseConstructor) calls.push(n)
      })
      assert.equal(calls.length,1)
      const c=calls[0],m=c.callee
      assert.equal(m.object.type,'SuperExpression')
      assert.equal(m.property.name,'_CTOR_')
      assert.equal(m._meta.clangBaseConstructor,names[i-1])
      assert.equal(m._meta.clangConstructorSymbol,byLine.get(target)._meta.clang.mangledName)
      assert.deepEqual(c.arguments.map(a=>a.type==='Literal'?a.value:a.name),arg===undefined?[]:[arg])
      entry.ctors.push([line,target,m._meta.clangConstructorSymbol])
    }
  }
  const found=Object.keys(units)
  if(expected)assert.deepEqual(found,expected)
  else expected=found
  console.log(run,found.length,Object.values(units).reduce((n,e)=>n+e.ctors.length,0))
}
assert.equal(expected.length,35)
fs.writeFileSync(D+'/review/'+last+'-bases.json',JSON.stringify(proof)+'\n',{flag:'wx'})
