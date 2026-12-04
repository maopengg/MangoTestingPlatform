import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import ts from 'typescript'
import { computed, reactive, ref } from 'vue'
import { parse } from '@vue/compiler-sfc'
import { loadModule } from './helpers/auth-config-harness.mjs'

const source = readFileSync(new URL('../src/views/apitest/case/composables/useCaseConfigurationSummary.ts', import.meta.url), 'utf8')
const tree = ts.createSourceFile('summary.ts', source, ts.ScriptTarget.Latest, true)
const hook = tree.statements.find(node => ts.isFunctionDeclaration(node)).getText(tree).replace('export ', '')
const code = ts.transpileModule(hook, { compilerOptions: { target: ts.ScriptTarget.ES2022 } }).outputText
function setup(fetch) {
  let dispose
  const state = new Function('ref', 'onScopeDispose', 'getApiCaseConfigurationSummary', `${code};return useCaseConfigurationSummary()`)(
    ref, fn => { dispose = fn }, fetch,
  )
  return { ...state, dispose: () => dispose() }
}
const summary = id => ({ id, has_sql: true, sql_count: 1, has_data_factory: false, data_factory_count: 0 })

test('SQL configuration shows actual scope, customized labels and all-environment defaults', () => {
  const component = readFileSync(new URL('../src/views/apitest/case/components/ApiCaseConfigurationDrawer.vue', import.meta.url), 'utf8')
  const ast = ts.createSourceFile('drawer.ts', parse(component).descriptor.scriptSetup.content, ts.ScriptTarget.Latest, true)
  const method = ast.statements.find(node => ts.isFunctionDeclaration(node) && node.name.text === 'executionEnvironments')
  const code = ts.transpileModule(method.getText(ast), { compilerOptions: { target: ts.ScriptTarget.ES2022 } }).outputText
  const enums = { environment_type: [{ value: 0, label: '测试环境' }, { value: 3, label: '自定义开发环境' }] }
  const format = new Function('enumStore', code + ';return executionEnvironments')(enums)
  const sql = configuration => ({ kind: 'sql', configuration })
  assert.equal(format(sql({ test_envs: [0, 3] })), '测试环境、自定义开发环境')
  assert.equal(format(sql({ test_envs: ['0'] })), '测试环境')
  assert.equal(format(sql({ test_envs: [99] })), '环境 99')
  for (const configuration of [{}, { test_envs: null }, { test_envs: [] }]) {
    assert.equal(format(sql(configuration)), '全部环境')
  }
  assert.equal(format(sql({ global_variable_id: 1 })), '见全局变量配置')
  assert.equal(format({ kind: 'data_factory', configuration: {} }), '—')
  assert.match(component, /#environments=/)
})

test('opening an empty configuration selector refreshes enums with loading and retry feedback', async () => {
  const component = readFileSync(new URL('../src/views/apitest/case/components/ApiCaseSearchFilters.vue', import.meta.url), 'utf8')
  const ast = ts.createSourceFile('case.ts', parse(component).descriptor.scriptSetup.content, ts.ScriptTarget.Latest, true)
  const method = ast.statements.find(node => ts.isFunctionDeclaration(node) && node.name.text === 'loadConfigurationSearchOptions')
  const code = ts.transpileModule(method.getText(ast), { compilerOptions: { target: ts.ScriptTarget.ES2022 } }).outputText
  const loading = ref(false), messages = []
  let requests = 0, resolve
  const enumStore = { api_case_configuration_filter: [], getEnum: async force => {
    assert.equal(force, true)
    requests++
    await new Promise(done => { resolve = done })
  } }
  const load = new Function('configurationOptionsLoading', 'props', 'Message', code + ';return loadConfigurationSearchOptions')(
    loading, { enumStore }, { warning: text => messages.push(text), error: text => messages.push(text) },
  )
  const pending = load(true)
  assert.equal(loading.value, true)
  await load(true)
  assert.equal(requests, 1)
  enumStore.api_case_configuration_filter = [{ key: 'has_sql', title: '有 SQL' }]
  resolve()
  await pending
  assert.equal(loading.value, false)
  assert.deepEqual(messages, [])
  await load(false)
  await load(true)
  assert.equal(requests, 1)
  enumStore.api_case_configuration_filter = []
  enumStore.getEnum = async () => {}
  await load(true)
  assert.equal(messages.length, 1)
  enumStore.getEnum = async () => { throw new Error('offline') }
  await load(true)
  assert.equal(messages.length, 2)
  assert.equal(loading.value, false)
})

test('one configuration selector disables only the opposite option and resets immediately', () => {
  const readModule = path => readFileSync(new URL(path, import.meta.url), 'utf8').replace(/^import .*\n/gm, '').replaceAll('export function', 'function')
  const compiled = ts.transpileModule(readModule('../src/views/apitest/search-filter-options.ts') + '\n' +
    readModule('../src/views/apitest/case/api-case-search-filter-options.ts'), { compilerOptions: { target: ts.ScriptTarget.ES2022 } }).outputText
  const resolveOptions = new Function(compiled + ';return resolveApiCaseSearchOptions')()
  const conditions = reactive([{ key: 'execution_configuration', value: [] }])
  const enumStore = { api_case_configuration_filter: ['has_sql', 'no_sql', 'has_data_factory', 'no_data_factory'].map(value => ({ value, label: value })) }
  const options = computed(() => resolveOptions(conditions[0], [], enumStore))
  assert.equal(options.value.length, 4)
  const disabled = key => options.value.find(item => item.value === key).disabled
  assert.ok(options.value.every(item => !item.disabled))
  conditions[0].value = ['has_sql']
  assert.equal(disabled('no_sql'), true)
  assert.equal(disabled('has_sql'), false)
  assert.equal(disabled('has_data_factory'), false)
  conditions[0].value = ['has_sql', 'no_data_factory']
  assert.equal(disabled('no_sql'), true)
  assert.equal(disabled('has_data_factory'), true)
  conditions[0].value = ['no_sql', 'has_data_factory']
  assert.equal(disabled('has_sql'), true)
  assert.equal(disabled('no_data_factory'), true)
  conditions[0].value = []
  assert.ok(options.value.every(item => !item.disabled))
  assert.ok(enumStore.api_case_configuration_filter.every(item => item.disabled === undefined))
})

test('page changes and disposal ignore late summary responses', async () => {
  const pending = []
  const state = setup(() => new Promise(resolve => pending.push(resolve)))
  const old = state.load([1])
  const current = state.load([2])
  pending[1]({ data: { test_point_counting_enabled: true, items: [summary(2)] } })
  await current
  pending[0]({ data: { test_point_counting_enabled: false, items: [summary(1)] } })
  await old
  assert.deepEqual(Object.keys(state.summaries.value), ['2'])
  assert.equal(state.testPointCountingEnabled.value, true)
  const closing = state.load([3])
  state.dispose()
  pending[2]({ data: { test_point_counting_enabled: false, items: [summary(3)] } })
  await closing
  assert.deepEqual(state.summaries.value, {})
  assert.equal(state.loading.value, false)
})

test('large pages use bounded batches rather than per-case requests', async () => {
  const calls = []
  const state = setup(async ids => { calls.push(ids); return { data: { test_point_counting_enabled: true, items: ids.map(summary) } } })
  await state.load([...Array.from({ length: 405 }, (_, index) => index + 1), 1, 0, NaN])
  assert.deepEqual(calls.map(ids => ids.length), [200, 200, 5])
  assert.equal(Object.keys(state.summaries.value).length, 405)
  assert.equal(state.loading.value, false)
})

test('failure and empty lists never fabricate a no-configuration result', async () => {
  let requests = 0
  const state = setup(async () => { requests++; throw new Error('offline') })
  await state.load([1])
  assert.equal(state.summaries.value[1], undefined)
  assert.equal(state.loading.value, false)
  await state.load([])
  assert.equal(requests, 2)
})

test('one response supplies column visibility, zero counts and current-page configuration', async () => {
  let enabled = true
  const state = setup(async ids => ({ data: { test_point_counting_enabled: enabled,
    items: ids.map(id => ({ ...summary(id), test_point_count: 1, test_point_scene_count: 0, parametrize_count: 1 })) } }))
  await state.load([1])
  assert.equal(state.testPointCountingEnabled.value, true)
  assert.equal(state.summaries.value[1].test_point_count, 1)
  enabled = false
  await state.load([])
  assert.equal(state.testPointCountingEnabled.value, false)
  assert.deepEqual(state.summaries.value, {})
})

test('case count column has a source explanation and does not show a fabricated zero on failure', () => {
  const page = readFileSync('src/views/apitest/case/index.vue', 'utf8')
  const { descriptor } = parse(page)
  assert.match(descriptor.template.content, /用例个数统计来源说明/)
  assert.match(page, /column.key !== 'test_point_count' \|\| testPointCountingEnabled.value/)
  assert.match(page, /test_point_count == null/)
  assert.match(page, /test_point_scene_count/)
})

test('case count tooltip mentions parameterization only when more than one group exists', () => {
  const page = parse(readFileSync('src/views/apitest/case/index.vue', 'utf8')).descriptor
  const ast = ts.createSourceFile('case.ts', page.scriptSetup.content, ts.ScriptTarget.Latest, true)
  const method = ast.statements.find(node => ts.isFunctionDeclaration(node) && node.name.text === 'testPointCountDescription')
  const code = ts.transpileModule(method.getText(ast), { compilerOptions: { target: ts.ScriptTarget.ES2022 } }).outputText
  const describe = new Function(`${code};return testPointCountDescription`)()
  for (const groups of [undefined, null, 0, 1]) {
    assert.equal(describe({ test_point_scene_count: 2, parametrize_count: groups }), '2 个测试点场景')
  }
  assert.equal(describe({ test_point_scene_count: 2, parametrize_count: 3 }), '2 个测试点场景 × 3 组参数化')
  assert.equal(describe({ test_point_scene_count: 0, parametrize_count: 1 }), '未标记测试点，按 1 个 Case 兜底')
  assert.equal(describe({ test_point_scene_count: 0, parametrize_count: 3 }), '未标记测试点，按 1 个 Case 兜底 × 3 组参数化')
})

test('review drawer uses supplied configuration without fetching the editing case', async () => {
  const component = readFileSync(new URL('../src/views/apitest/case/components/ApiCaseConfigurationDrawer.vue', import.meta.url), 'utf8')
  const ast = ts.createSourceFile('drawer.ts', parse(component).descriptor.scriptSetup.content, ts.ScriptTarget.Latest, true)
  const methods = ast.statements.filter(node => ts.isFunctionDeclaration(node) && ['openSnapshot', 'load', 'onVisibilityChange'].includes(node.name.text))
    .map(node => ts.transpileModule(node.getText(ast), { compilerOptions: { target: ts.ScriptTarget.ES2022 } }).outputText).join('\n')
  let requests = 0, invalidations = 0
  const state = {
    snapshot: ref(null), summary: ref(null), visible: ref(false), loading: ref(true), failed: ref(true),
    detailPermission: ref('api.case:read'), title: ref(''),
    permissions: { hasPermission: () => true },
    pagination: { page: 3, setTotalSize(value) { this.total = value } },
    invalidateRequests: () => { invalidations++ },
    cloneLosslessJson: value => structuredClone(value),
    getApiCaseConfigurationDetails: () => { requests++; throw new Error('must not fetch editing configuration') },
  }
  const methodsUnderTest = new Function(...Object.keys(state), `${methods};return {openSnapshot,load,onVisibilityChange}`)(...Object.values(state))
  const details = { id: 29, name: 'Review snapshot', sql_count: 1, data_factory_count: 0,
    items: [{ kind: 'sql', configuration: { sql: 'select 1' } }] }
  methodsUnderTest.openSnapshot(details, 'api.case:read')
  assert.deepEqual(state.summary.value, details)
  assert.equal(state.pagination.page, 1)
  assert.equal(state.pagination.total, 1)
  assert.equal(state.visible.value, true)
  assert.equal(state.loading.value, false)
  await methodsUnderTest.load()
  assert.equal(requests, 0)
  methodsUnderTest.onVisibilityChange(false)
  assert.equal(state.snapshot.value, null)
  assert.equal(state.summary.value, null)
  assert.equal(invalidations, 2)
  methodsUnderTest.openSnapshot(details)
  details.items[0].configuration.sql = 'changed'
  assert.equal(state.summary.value.items[0].configuration.sql, 'select 1')
})

test('readonly factory opens the shared field preview with case overrides and cannot save', async t => {
  const { factoryEditor, factoryRecord } = await import('./helpers/factory-editor-harness.mjs')
  const h = factoryEditor({ props: { readonly: true } }); t.after(h.cleanup)
  const record = factoryRecord(); await h.openReadonly(record)
  assert.equal(h.visible.value, true)
  assert.equal(h.fieldRows.value[0].name, 'name')
  assert.deepEqual(h.form.field_overrides, record.field_overrides)
  assert.equal(h.readonlyError.value, false)
  assert.equal(h.editorPending.fields, false)
  assert.equal(await h.save(), false)
  assert.equal(h.calls.length, 0)
})
