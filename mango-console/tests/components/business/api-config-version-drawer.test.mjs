import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import { compileScript, compileStyle, compileTemplate, parse } from '@vue/compiler-sfc'

test('active version comparison drawer compiles and compares independently loaded configurations', () => {
  const filename = 'src/components/business/apitest/ApiVersionCompareDrawer.vue'
  const source = fs.readFileSync(filename, 'utf8')
  const { descriptor, errors } = parse(source, { filename })
  assert.deepEqual(errors, [])
  const script = compileScript(descriptor, { id: filename })
  assert.deepEqual(compileTemplate({ id: filename, filename, source: descriptor.template.content,
    compilerOptions: { bindingMetadata: script.bindings } }).errors, [])
  for (const style of descriptor.styles) {
    assert.deepEqual(compileStyle({ id: filename, filename, source: style.content, scoped: style.scoped }).errors, [])
  }
  for (const contract of ['loadTargetPayload', 'leftComparePayload', 'rightPayload', 'loadSidePayload',
    'stringifyLosslessJson', '两个版本的可编辑配置一致', '版本比对']) {
    assert.ok(source.includes(contract), contract)
  }
  assert.ok(!source.includes('getApiConfigVersionDetail'), 'removed generic snapshot endpoint must not return')
})
