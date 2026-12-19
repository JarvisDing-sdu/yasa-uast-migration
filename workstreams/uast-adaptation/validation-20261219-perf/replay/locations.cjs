// Inventory write-back and converted-index candidates. Duplicated template or
// header occurrences need not be independent diagnoses.
const { D }=process.env
const fs=require('node:fs'), path=require('node:path')
const { read }=require('./order_check.cjs')
const [round,...projects]=process.argv.slice(2)
const items={}
for(const p of projects){
  const dir=path.join(D,round,p), rows=read(dir+'/manifest.json').results
  const group={}
  let total=0
  for (const r of rows) {
    const count=(r.conversionDiagnostics.index_conversion_semantics||0)+(r.conversionDiagnostics.assignment_location_semantics||0)
    if(!count)continue
    total+=count
    const stack=[read(path.join(dir,r.output))]
    while(stack.length) {
      const n=stack.pop()
      if(!n || typeof n!=='object')continue
      if(Array.isArray(n)){for(let i=n.length;i>0;--i) stack.push(n[i-1]);continue}
      let tag
      if(n.type==='AssignmentExpression'&&n.left?.type==='CallExpression'&&!n.left._meta?.clangIndexedReference&&
          !n.left._meta?.clangStoragePath)tag='write'
      if(n._meta?.clangDeferredAssignment)tag='deferred'
      if(n.type==='CallExpression'&&n.callee?.property?.name==='operator[]'&&n.arguments[0]?.type==='CastExpression')tag='cast'
      if(tag) {
        const call=n.left||n, recv=call.callee?.object, arg=call.arguments?.[0], m=call._meta
        const place=m?.originalLocation
        const property=call.callee?.property?.name||call.callee?.name||n._meta?.clangDeferredAssignment?.operator
        const receiver=recv?._meta?.clang?.type||call.callee?._meta?.clang?.type
        const pos=(place?path.relative(D,place.sourcefile)+':'+place.start.line:'?')+':'+call.loc?.start.column
        const key=[tag,property,receiver,arg?.expression?._meta?.clang?.type||arg?._meta?.clang?.type,arg?.as?._meta?.clangType].join(' ')
        const bucket=(group[key]??={total:0,sites:{}})
        bucket.total++
        bucket.sites[pos]=(bucket.sites[pos]||0)+1
      }
      for(const k in n)if(!['loc','_meta','parent'].includes(k)&&n[k]&&typeof n[k]==='object')stack.push(n[k])
    }
  }
  const sorted=Object.entries(group).sort((a,b)=>b[1].total-a[1].total)
  console.log(p,total,'diagnostics and',sorted.reduce((s,[,r])=>s+r.total,0),'candidate sites with multiplicity')
  for(const [key,row] of sorted.slice(0,7))console.log(' ',row.total,Object.keys(row.sites).length,key,Object.keys(row.sites)[0])
  items[p]={total,groups:group}
}
fs.writeFileSync(path.join(D,'review',round+'-locations.json'),JSON.stringify(items))
