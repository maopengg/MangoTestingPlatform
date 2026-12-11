import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { parse, compileScript, compileTemplate, compileStyle } from '@vue/compiler-sfc'

const filename = fileURLToPath(new URL('../../../src/views/apitest/info/details/components/ApiInfoVersionPanel.vue', import.meta.url))
const source = readFileSync(filename, 'utf8')
const { descriptor, errors } = parse(source, { filename })
assert.deepEqual(errors, [])
const script = compileScript(descriptor, { id: 'info-versions' })
assert.deepEqual(compileTemplate({ source: descriptor.template.content, filename, id: 'info-versions',
  compilerOptions: { bindingMetadata: script.bindings } }).errors, [])
for (const style of descriptor.styles) {
  assert.deepEqual(compileStyle({ source: style.content, filename, id: 'info-versions', scoped: true }).errors, [])
}
for (const operation of ['createApiInfoVersion', 'getApiInfoVersionDetail', 'publishApiInfoVersion',
  'checkoutApiInfoVersion', 'deleteApiInfoVersion']) assert.ok(source.includes(operation))
assert.match(source, /detail\.configuration/)
assert.match(source, /release_id: selectedRevision\.value\.id/)
assert.doesNotMatch(source, /detail\.payload|revision_id:/)
assert.match(source, /request !== selectRequestSeq/)
assert.match(source, /request !== listRequest/)
assert.match(source, /target = props\.apiInfoId/)
assert.match(source, /:loading="publishing"/)
assert.match(source, /onDeactivated\(close\)/)
assert.match(source, /onBeforeUnmount\(close\)/)
