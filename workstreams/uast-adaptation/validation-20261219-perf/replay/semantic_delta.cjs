// Only inspect changed trees. Reverse narrow, source-checked transformations;
// compare everything else including reference identity, location and child order.
const fs = require('node:fs')
const path = require('node:path')
const zlib = require('node:zlib')
const assert = require('node:assert/strict')
const {digestText} = require('./fingerprint.cjs')
const {D} = process.env
const load = p => JSON.parse(fs.readFileSync(p))
function tree(file) {
  return fs.existsSync(file) ? load(file) : JSON.parse(zlib.zstdDecompressSync(fs.readFileSync(file+'.zst')))
}
const sources = new Map()
const sourceFor = meta => {
  const {sourcefile, start} = meta.originalLocation
  if (!sources.has(sourcefile)) sources.set(sourcefile,fs.readFileSync(sourcefile,'utf8').split('\n'))
  return {site:path.relative(D,sourcefile)+'#'+start.line,line:start.line,code:sources.get(sourcefile)[start.line-1].trim()}
}
const recast = new Set([819,968,1023,1077,1235,1446,1463,1755,1772])
const {ordering,integerIdentity} = require('./order_check.cjs')
function compare(project, before, after, entry) {
  const from=tree(before), to=tree(after)
  const a=from._meta.clangBackend.unsupported,b=to._meta.clangBackend.unsupported
  const events=[], counters={...a}
  const defaults=(a.template_default_binding||0)-(b.template_default_binding||0)
  if (defaults) {
    assert.equal(project,'flatbuffers')
    const proof=require('./prove_defaults.cjs').proof(to)
    assert.equal(defaults,proof.sites)
    events.push({kind:'template-defaults',sites:defaults,copies:proof.occurrences})
  }
  let writes=0,indices=0
  function reverse(n,prop,parent,newer) {
    const m=n._meta
    if (n.type!=='CallExpression' || !m) return
    const write = parent?.type==='AssignmentExpression'&&prop==='left'
    if (newer && n.arguments?.[0]?._meta?.clangSignedIndexBits) {
      const cast=n.arguments[0], bits=cast._meta.clangSignedIndexBits
      const {site,code}=sourceFor(m)
      const type=n.callee.object._meta.clang.type
      assert.equal(project,'bullet')
      assert.equal(n.callee.property.name,'operator[]')
      assert.ok(n.callee.property._meta.clangDeclarationId && !write)
      assert.ok(code.includes('[') && cast.type==='CastExpression')
      assert.equal(cast.as._meta.clangType,'int')
      assert.equal(cast.expression._meta.clang.type,'unsigned int')
      assert.equal(bits,32)
      assert.match(type,/^(?:const )?btAlignedObjectArray<|^btShapeMatrix$/)
      const field=type==='btShapeMatrix'?'m_vec':'m_data'
      assert.equal(m.clangIndexedReference,field)
      const header=field==='m_vec'?'BulletCollision/CollisionShapes/btMiniSDF.h':'LinearMath/btAlignedObjectArray.h'
      const declaration=fs.readFileSync(path.join(D,project,'src',header),'utf8')
      assert.match(declaration,field==='m_vec'?/return m_vec\[i\];/:/return m_data\[n\];/)
      if(site.endsWith('btHashMap.h#453')) {
        assert.equal(cast.expression.name,'hash')
        assert.ok(code.includes('m_hashTable[hash]'))
      }
      events.push({kind:'signed-index',site,field,type,bits})
      delete m.clangIndexedReference
      delete cast._meta.clangSignedIndexBits
      indices++
    }
    if (newer && m.clangStoragePath) {
      const {site,line,code}=sourceFor(m)
      const parts=m.clangStoragePath
      if(parts.length===4) {
        assert.equal(project,'bullet')
        assert.deepEqual(parts,['m_vec',0,'m_floats',1])
        assert.ok(write && n.callee.object.name==='dN' && n.callee.property.name==='operator()')
        const [i,j]=n.arguments.map(v=>v.value)
        assert.ok(i>=0 && i<32 && j>=0 && j<3 && code.replace(/\s/g,'').startsWith('dN('+i+','+j+')='))
        events.push({kind:'matrix',site,i,j,write})
      } else {
        assert.equal(parts.length,1)
        const member=n.callee.property.name
        assert.equal(n.arguments.length,0)
        if(write) {
          assert.equal(project,'geographic')
          assert.ok(['Xn','Yn'].includes(n.callee.object.name) && member==='y' && parts[0]==='_y' && line===90)
          assert.ok(code.includes(n.callee.object.name+'.y()'))
        }
        events.push({kind:'field',site,member,parts,write})
      }
      if (write) writes++
      delete m.clangStoragePath
    }
    if (newer && ['map','unordered_map'].includes(m.clangStdSubscript)) {
      assert.equal(n.callee.type,'MemberAccess')
      assert.equal(n.callee.property.name,'operator[]')
      assert.ok(n.callee.property._meta.clangDeclarationId)
      assert.equal(n.arguments.length,1)
      assert.equal(m.clangIndexedReference,'<std::'+m.clangStdSubscript+'.elements>')
      const {site,code}=sourceFor(m)
      const key=m.clangStringKey
      if(key!==undefined) {
        assert.equal(n.callee.object.property.name,'known_attributes_')
        assert.equal(/^known_attributes_\["([^"]+)"\]\s*=\s*true;/.exec(code)[1],key)
        assert.equal(n.arguments[0].arguments[0].value,key)
      } else if(project==='spatial') {
        assert.equal(n.callee.object.name,'nodesInLevel')
        assert.ok(code.includes('nodesInLevel['))
        if(write) assert.ok(n.arguments[0].property.name==='m_level' && code.startsWith('nodesInLevel[tmpEntry.m_pNode->m_level] ='))
      } else {
        assert.equal(project,'zxing')
        assert.equal(n.callee.object.property.name,'_values')
        assert.ok(code.includes('_values[value]') && n.arguments[0].name==='value')
      }
      events.push({kind:m.clangStdSubscript,site,key,write})
      if(write) writes++
      n.arguments.unshift(n.callee.object)
      n.callee=n.callee.property
      delete m.clangStdSubscript
      delete m.clangStringKey
      delete m.clangIndexedReference
    }
    if(project==='recast' && n.callee?.property?.name==='operator[]' &&
        m.originalLocation?.sourcefile?.endsWith('/RecastRegion.cpp') && recast.has(m.originalLocation.start.line)) {
      if (newer && m.clangIndexedReference==='m_data' && n.arguments[0].type!=='CastExpression') {
        if(m.originalLocation.start.line>=1400) {
          assert.equal(m.clangIndexedOwner,'m_impl')
          delete m.clangIndexedOwner
        }
        delete m.clangIndexedReference
        events.push({kind:'widening',site:sourceFor(m).site})
        indices++
      } else if(!newer && !m.clangIndexedReference && n.arguments[0].type==='CastExpression') {
        assert.equal(n.arguments[0].as._meta.clangType,m.originalLocation.start.line<1400?'long':'int')
        assert.match(n.arguments[0].expression._meta.clang.type,/^(const )?unsigned short$/)
        n.arguments[0]=n.arguments[0].expression
      }
    }
  }
  // Do not ignore node hashes for exact matches. Changed trees can have
  // different hashes up to their root, so check the underlying nodes here.
  const scrub = (doc,newer) => {
    const {order}=ordering(doc)
    return JSON.stringify(doc,function (k,v){
      if(k==='nodehash') return undefined
      if(newer && defaults && k==='defaultArgument' && this.kind==='TemplateTemplateParmDecl' && v.target) {
        const {target,...original}=v
        return original
      }
      if(v && typeof v==='object' && typeof v.type==='string') {
        order(v)
        reverse(v,k,this,newer)
      }
      return v
    })
  }
  const x=scrub(from,false)
  to._meta.clangBackend.unsupported=a
  const y=scrub(to,true)
  for(const [label,num] of [['assignment_location_semantics',writes],['index_conversion_semantics',indices],['template_default_binding',defaults]]) {
    if(num) {
      assert.ok(counters[label]>=num,label)
      if (!(counters[label]-=num)) delete counters[label]
    }
  }
  assert.deepEqual(counters,b)
  const original=digestText(x).sha256,revised=digestText(y).sha256
  const check={entry,original,revised,equal:original===revised,events,writes,indices,defaults}
  if (!check.equal) {
    const first=integerIdentity(x),last=integerIdentity(y)
    check.integerCounts=[first.count,last.count]
    check.withoutIntegerAddresses=[first,last].map(v=>digestText(v.text).sha256)
    check.integerOnly=check.withoutIntegerAddresses[0]===check.withoutIntegerAddresses[1]
    if(!check.integerOnly) {
      try { check.additionalIdentity=require('./identity_check.cjs').compareIdentity(x,y) }
      catch {
        if(process.env.DELTA_DEBUG) require(process.env.DELTA_DEBUG).diff(first.text,last.text,2)
      }
    }
  }
  return check
}
const run=process.argv[2]||'final'
const projects=process.argv.length>3?process.argv.slice(3):'haru xlsx webp recast zxing geographic taglib bullet spatial flatbuffers'.split(' ')
const review=path.join(D,'review')
fs.mkdirSync(review,{recursive:true})
let errors=0
for(const p of projects) {
  const orig=path.join(D,['webp','spatial','flatbuffers'].includes(p)?'dev0':'before',p)
  const updated=path.join(D,run,p)
  const a=load(orig+'.hashes.json'), b=load(updated+'.hashes.json')
  assert.deepEqual(Object.keys(a).sort(),Object.keys(b).sort())
  const rows=load(path.join(updated,'manifest.json')).results
  const changed=rows.filter(r=>a[r.entryId].sha256!==b[r.entryId].sha256)
  const data=[]
  for(const r of changed) {
    const rec=compare(p,path.join(orig,r.output),path.join(updated,r.output),r.entryId)
    rec.file=path.relative(D,r.sourceFile)
    if(!rec.equal && !rec.integerOnly && !rec.additionalIdentity) {
      if(errors<8) console.error('unexplained',rec.file)
      errors++
    }
    data.push(rec)
  }
  const total=rows.length, writes=data.reduce((s,v)=>s+v.writes,0),indices=data.reduce((s,v)=>s+v.indices,0)
  const unexplained=data.filter(r=>!r.equal&&!r.integerOnly&&!r.additionalIdentity).length
  console.log(p,total,'changed',data.length,'writes',writes,'indices',indices,'unexplained',unexplained)
  fs.writeFileSync(path.join(review,run+'-delta-'+p+'.json'),JSON.stringify({total,changed:data.length,writes,indices,unexplained,data}))
}
assert.equal(errors,0)
