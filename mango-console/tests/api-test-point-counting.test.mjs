import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { parse, compileScript, compileTemplate } from '@vue/compiler-sfc'
import { loadModule } from './helpers/auth-config-harness.mjs'

const form = loadModule('src/views/apitest/case/details/scenario-form.ts')

test('new scenarios default off while editing preserves saved flags and old null stays off', () => {
  assert.equal(form.scenarioFormValues().is_test_point, false)
  for (const scenario of [{}, { is_test_point: null }, { is_test_point: false }]) {
    assert.equal(form.scenarioFormValues(scenario).is_test_point, false)
  }
  assert.equal(form.scenarioFormValues({ is_test_point: true }).is_test_point, true)
})

test('scenario form initial state and reset both default off without leaking a prior enabled value', () => {
  const config = loadModule('src/views/apitest/case/details/config.ts', {
    vue: { ref: value => ({ value }) },
    '@arco-design/web-vue': { Message: { error() {} } },
    '@/utils/form': { isValidInteger: () => true },
  })
  const field = config.createScenarioFormItems().find(item => item.key === 'is_test_point')
  assert.equal(field.value.value, false)
  field.value.value = true
  field.reset()
  assert.equal(field.value, false)
})

test('create and rename payloads preserve the explicit test-point flag without changing execution fields', () => {
  const values = form.scenarioFormValues({ name: 'Example', is_test_point: false, allow_failure: true })
  const original = structuredClone(values)
  const created = form.scenarioSubmitPayload(values, { id: 2, api_info: { id: 3 } }, 'create', null)
  const updated = form.scenarioSubmitPayload(values, { id: 2 }, 'edit', 5)
  assert.equal(created.is_test_point, false)
  assert.equal(created.allow_failure, true)
  assert.equal(created.case_detailed, 2)
  assert.equal(updated.id, 5)
  assert.equal(updated.is_test_point, false)
  assert.deepEqual(values, original)
})

test('scenario and frozen snapshot headers compile with test-point indicators', () => {
  for (const file of ['ApiCaseScenarioHeader.vue', 'ApiCaseVersionSnapshot.vue']) {
    const filename = `src/views/apitest/case/details/components/${file}`
    const { descriptor } = parse(readFileSync(filename, 'utf8'), { filename })
    const script = compileScript(descriptor, { id: 'test-points' })
    const template = compileTemplate({ source: descriptor.template.content, filename, id: 'test-points',
      compilerOptions: { bindingMetadata: script.bindings } })
    assert.deepEqual(template.errors, [])
    assert.match(descriptor.template.content, /is_test_point === true/)
  }
})

test('report summary reads its saved API unit and unexecuted points independently from current settings', () => {
  const report = loadModule('src/views/report/details/report-overview.ts', {
    '@/utils/format/module-path': { formatModulePath: () => '' },
  })
  const summary = report.parseReportSummary({ code: 200, data: {
    count: 2, success_count: 1, not_executed_count: 1, api_counting_label: 'API 测试点',
  } })
  assert.equal(summary.api_counting_label, 'API 测试点')
  assert.equal(summary.not_executed_count, 1)
  assert.equal(summary.count, 2)
  assert.equal(report.parseReportSummary({ code: 200, data: { count: 0 } }).api_counting_label, '')
})
