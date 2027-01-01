const fs = require('node:fs')
const path = require('node:path')
module.exports = class BenchReporter {
  constructor(runner) {
    const result = {stats: {tests:0, passes:0, failures:0, pending:0}, passes:[],failures:[],pending:[]}
    const dir=process.env.YASA_BENCH_RESULTS
    const log=(status,t,err)=>{
      const rec={title:t.fullTitle(), duration:t.duration ?? null, ...(err ? {err:{message:err.message||String(err),stack:err.stack || ''}}:{})}
      result[status].push(rec)
      result.stats[status]++
      result.stats.tests++
      fs.appendFileSync(path.join(dir,'events.jsonl'),JSON.stringify({status,...rec})+'\n')
    }
    runner.on('pass',t=>log('passes',t))
    runner.on('pending',t=>log('pending',t))
    runner.on('fail',(t,e)=>log('failures',t,e))
    runner.on('end',()=>fs.writeFileSync(path.join(dir,'result.json'),JSON.stringify(result,null,2)+'\n'))
  }
}
