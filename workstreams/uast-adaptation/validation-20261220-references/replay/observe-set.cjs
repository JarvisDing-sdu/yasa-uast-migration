// Record concrete integers present in an already-evaluated abstract value.
// Unknowns are NOT empty sets. Do not rewrite a symbolic expression, evaluate
// the test or project away non-integer alternatives to obtain a match.
'use strict'
const {appendFileSync} = require('node:fs')
function inspect(v, depth = 0) {
  if (v?.type === 'Literal' && Number.isSafeInteger(v.value)) return [v.value]
  if (depth > 4 || v?.vtype !== 'union' || !v.value?.length || v.value.length > 16) return null
  const members = []
  for (const candidate of v.value) {
    const part = inspect(candidate, depth + 1)
    if (part === null) return null
    members.push(...part)
  }
  return [...new Set(members)].sort((a, b) => a - b)
}
module.exports = function install(Analyzer, config, path) {
  if (!path) throw new Error('missing observation output')
  const original = Analyzer.prototype.buildCallArgs
  Analyzer.prototype.buildCallArgs = function (...args) {
    const out = Reflect.apply(original, this, args)
    const node = args[0]
    if (!config.makeAllCG && node?.type === 'CallExpression' && node.callee?.name === 'observe_integer') {
      const [first, second] = out.args
      const loc = node._meta?.originalLocation
      appendFileSync(path, JSON.stringify({
        file: loc?.sourcefile, line: loc?.start?.line, count: out.args.length, site: inspect(second?.value),
        values: inspect(first?.value), kind: first?.value?.vtype || first?.value?.type || null
      }) + '\n')
    }
    return out
  }
}
