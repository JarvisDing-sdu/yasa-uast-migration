// Attribution only. This does not replace standalone.cjs's exact whole-tree comparison.
// Compare the ordered field list and the ordered list of other members independently.
// Only template specializations of one template, at the same physical extent, may permute.
const fs=require('node:fs'), path=require('node:path'), zlib=require('node:zlib')
const {digestText}=require('./fingerprint.cjs')
const {D}=process.env
const isField=node=>node?._meta?.clang?.kind==='FieldDecl'
const isSpec=node=>node?.loc && ((node._meta?.clang?.kind==='ClassTemplateSpecializationDecl' &&
  node._meta.clangTemplate?.kind==='ClassTemplateDecl') || (['Noop','FunctionDefinition'].includes(node.type) &&
  node._meta?.clangTemplate?.kind==='FunctionTemplateDecl' && node._meta.clang?.mangledName))
const read=file=>JSON.parse(fs.existsSync(file)?fs.readFileSync(file):zlib.zstdDecompressSync(fs.readFileSync(file+'.zst')))
function group(body,stats) {
  for(let i=0; i<body.length;) {
    const a=body[i]
    if(!isSpec(a)) {i++; continue}
    let j=i+1
    while(j<body.length && isSpec(body[j]) &&
        body[j]._meta.clangTemplate.name===a._meta.clangTemplate.name &&
        JSON.stringify(body[j].loc)===JSON.stringify(a.loc)) j++
    if(j>i+1) {
      const batch=body.slice(i,j)
      const key=x=>x._meta.clangTemplate.kind==='FunctionTemplateDecl'?x._meta.clang.mangledName:x.type==='Noop'?'':x.id.name
      batch.sort((x,y)=>key(x)<key(y)?-1:key(x)>key(y)?1:0)
      if (batch.some((v,k)=>v!==body[i+k])) {
        stats.groups++
        for (let k=0;k<batch.length;k++) body[i+k]=batch[k]
      }
    }
    i=j
  }
}
// Each invocation has its own mapping and never replaces declaration IDs.
function ordering(doc) {
  const functions=new Map()
  const stats={fields:0,groups:0,sets:0}
  let complete=false
  function remember(v) {
    const meta=v._meta
    if ((v.type==='FunctionDefinition'||v.type==='Noop')&&meta?.clang?.kind==='FunctionDecl'&&meta.clang.id&&v.loc?.start) {
      const id=meta.clang.id, loc=v.loc.start, prior=functions.get(id)
      if (!functions.has(id)) functions.set(id,loc)
      else if(prior && (prior.line!==loc.line || prior.column!==loc.column)) functions.set(id,null)
    }
  }
  function order(v) {
    if(!complete)remember(v)
    const meta=v._meta
    if(v.type==='Identifier'&&meta?.clangCandidates?.length>1){
      const candidates=meta.clangCandidates
      // A declaration can appear later than the first use in JSON traversal
      // (e.g. inline lambda). Index the whole document once before concluding
      // that an identity is missing. Never use name-only or address sorting.
      if(!complete && doc && candidates.some(c=>!functions.has(c.id))) {
        const stack=[doc]
        while(stack.length) {
          const n=stack.pop()
          if(n.type) remember(n)
          for(const k in n) if(n[k] && typeof n[k]==='object') stack.push(n[k])
        }
        complete=true
      }
      if(candidates.every(c=>functions.get(c.id))) {
        const old=[...candidates]
        candidates.sort((a,b)=>{
          const x=functions.get(a.id),y=functions.get(b.id)
          return y.line-x.line || y.column-x.column
        })
        if(old.some((v,k)=>v!==candidates[k])) stats.sets++
      }
    }
    if(v.type==='ClassDefinition' && Array.isArray(v.body)&&v.body.some(isField)) {
      const fields=v.body.filter(isField), rest=v.body.filter(c=>!isField(c))
      if(fields.some((v2,i)=>v2!==v.body[i]))stats.fields++
      v.body=fields.concat(rest)
    }
    if(v.type==='CompileUnit'||v.type==='ClassDefinition'||v.type==='Sequence') {
      const items=v.type==='Sequence'?v.expressions:v.body
      if(Array.isArray(items))group(items,stats)
    }
  }
  return {order,stats}
}
function scrub(t) {
  const {order,stats}=ordering(t)
  const text=JSON.stringify(t,(k,v)=>{
    if(k==='nodehash')return undefined
    if(v && typeof v.type==='string')order(v)
    return v
  })
  return {text,stats}
}
// Clang may share an integer literal object among instantiations or deserialize
// a fresh copy for each. A second comparison ignores precisely those addresses,
// and refuses to do so if an address is also used in any other field.
function integerIdentity(text) {
  const ids=new Set()
  const stripped=text.replace(/("clang":\{"kind":"IntegerLiteral","id":)"(0x[\da-f]+)"/g,(_,prefix,id)=>{
    ids.add(id)
    return prefix+'"@integer"'
  })
  for(const token of stripped.matchAll(/"(0x[\da-f]+)"/g))
    if(ids.has(token[1])) throw Error('integer AST address was used outside IntegerLiteral metadata')
  return {text:stripped,count:ids.size}
}
module.exports={ordering,read,scrub,integerIdentity}
if (require.main===module) {
  const [run,...projects]=process.argv.slice(2)
  for(const p of projects) {
    const root=path.join(D,run)
    const review=path.join(D,'review',run+'-single-'+p+'.json')
    const rows=read(review).results.filter(r=>!r.equal)
    const out=[]
    for(const r of rows) {
      const name=r.entry+'.json'
      const a=scrub(read(path.join(root,p,name))), b=scrub(read(path.join(root,'single',p,name)))
      const bulk=digestText(a.text).sha256,single=digestText(b.text).sha256
      const rec={entry:r.entry,file:r.file,bulk,single,equal:bulk===single,changes:[a.stats,b.stats]}
      if(!rec.equal) {
        const x=integerIdentity(a.text),y=integerIdentity(b.text)
        rec.integerCounts=[x.count,y.count]
        rec.withoutIntegerAddresses=[x,y].map(v=>digestText(v.text).sha256)
        rec.integerOnly=rec.withoutIntegerAddresses[0]===rec.withoutIntegerAddresses[1]
        if(!rec.integerOnly) {
          console.log('other',r.file)
          if(process.env.DELTA_DEBUG)require(process.env.DELTA_DEBUG).diff(x.text,y.text,2)
        }
      }
      out.push(rec)
    }
    console.log(p,'originally different',rows.length,'explained by order alone',out.filter(r=>r.equal).length,
      'also integer identity',out.filter(r=>r.integerOnly).length)
    fs.writeFileSync(path.join(D,'review',run+'-order-'+p+'.json'),JSON.stringify(out))
    if(!out.every(r=>r.equal||r.integerOnly))process.exitCode=1
  }
}
