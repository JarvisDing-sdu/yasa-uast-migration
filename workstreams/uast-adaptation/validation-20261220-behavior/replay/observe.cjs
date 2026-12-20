// Test runner only. One observer on a disposable worker copy, after its normal imports.
// Record already evaluated integer arguments; do not read the reference file, traverse
// expressions, reconstruct values, change the call, or run the test program here.
'use strict'
const {appendFileSync} = require('node:fs')
function install(Analyzer, config, path) {
  if (!path) throw new Error('missing observation output')
  const build = Analyzer.prototype.buildCallArgs
  Analyzer.prototype.buildCallArgs = function (...args) {
    const built = Reflect.apply(build, this, args)
    const node = args[0]
    if (!config.makeAllCG && node?.type === 'CallExpression' && node.callee?.name === 'observe_integer') {
      const [first, second] = built.args
      const word = v => ({
        kind: v?.type || null,
        value: v?.type === 'Literal' && Number.isSafeInteger(v.value) ? v.value : null
      })
      const original = node._meta?.originalLocation
      const event = {
        count: built.args.length, first: word(first?.value), second: word(second?.value),
        file: original?.sourcefile, line: original?.start?.line
      }
      appendFileSync(path, JSON.stringify(event) + '\n')
    }
    return built
  }
}
module.exports = install
