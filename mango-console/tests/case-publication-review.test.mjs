import assert from 'node:assert/strict'
import fs from 'node:fs'
import test from 'node:test'
import ts from 'typescript'
import { loadFeedbackModule } from './helpers/load-feedback-modules.mjs'
import { parse } from '@vue/compiler-sfc'
import * as Vue from 'vue'
import Arco from '@arco-design/web-vue'
import { renderToString } from '@vue/server-renderer'

const root = new URL('../', import.meta.url)
const read = (path) => fs.readFileSync(new URL(path, root), 'utf8')
const source = read('src/components/business/publication/CasePublicationReviewModal.vue')
const { descriptor } = parse(source)
const configurationTags = parse(read('src/components/display/CaseExecutionConfigurationTags.vue')).descriptor
const CaseExecutionConfigurationTags = Vue.defineComponent({
  props: ['sqlCount', 'factoryCount'],
  render: Vue.compile(configurationTags.template.content),
})

test('shared execution configuration renders named tags and consistent empty states', async () => {
  for (const [sqlCount, factoryCount, expected, absent] of [
    [90, 0, ['SQL 90'], ['数据工厂', '无']],
    [1, 7, ['SQL 1', '数据工厂 7'], ['无']],
    [0, 1, ['数据工厂 1'], ['SQL']],
    [0, 0, ['无'], ['SQL', '数据工厂']],
    [undefined, undefined, ['—'], ['无', 'SQL', '数据工厂']],
  ]) {
    const app = Vue.createSSRApp({ render: () => Vue.h(CaseExecutionConfigurationTags, { sqlCount, factoryCount }) })
    for (const name of ['Space', 'Tag']) app.component('A' + name, Arco[name])
    const html = await renderToString(app)
    for (const text of expected) assert.ok(html.includes(text), `Missing ${text}`)
    for (const text of absent) assert.ok(!html.includes(text), `Unexpected ${text}`)
  }
})
const file = ts.createSourceFile('review.ts', descriptor.scriptSetup.content, ts.ScriptTarget.Latest, true)
const functions = file.statements.filter(ts.isFunctionDeclaration)
  .map((node) => ts.transpileModule(node.getText(file), { compilerOptions: { target: ts.ScriptTarget.ES2022 } }).outputText).join('\n')
const rulesScript = ts.transpileModule(read('src/components/business/publication/case-publication-review.ts'), {
  compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.CommonJS },
}).outputText
const rules = {}
new Function('exports', rulesScript)(rules)
const { reviewRequirements, requiresCaseReview, reviewRequirementParts, readPublicationReview, checkPublicationResponse } = rules
const versionTime = '2026-01-01T00:00:00.000001Z'
const summary = id => ({ code: 200, data: { id, release_id: id + 100, name: `Case ${id}`, status: 1, sql_count: 0, factory_count: 0, scenario_tags: [], publication_status: 'prepublished', eligibility_reasons: [], expected_update_time: versionTime } })

function setup() {
  const calls = [], emitted = []
  const state = {
    ...loadFeedbackModule('@/utils/request/load-error'),
    loading: { value: false }, publishing: { value: false }, acknowledged: { value: false },
    canPublish: { value: true }, domain: { value: 'api' }, ids: { value: [1, 2, 3] },
    visible: { value: true }, rows: { value: [1, 2, 3].map(id => ({ id, release_id: id + 100, reviewConfirmed: true, expected_update_time: versionTime })) },
    configurationDrawerRef: { value: { openSnapshot: (...args) => calls.push(args), close() {} } },
    displayRows: { value: [{ id: 1 }, { id: 2, disabled: true }, { id: 3 }] },
    selectedIds: { value: [] }, permissions: { hasPermission: () => true },
    detailVisible: { value: false }, detailCaseId: { value: null },
    requiresCaseReview, readPublicationReview, checkPublicationResponse,
    approveApiCasePrepublicationBatch: async (items) => {
      assert.ok(items.every(item => item.expected_update_time === versionTime))
      calls.push(items.map(item => item.case_id))
      return { code: 200, data: items.map(({ case_id, release_id }) => ({ case_id, release_id, version_no: 1 })) }
    },
    putUiCasePublication: async (id) => { calls.push(id); return { code: 200 } }, putPytestCasePublication: async (id) => { calls.push(id); return { code: 200 } },
    Message: { success: () => {}, warning: (message) => calls.push({ warning: message }), error: message => calls.push({ error: message }) },
    emit: (...args) => emitted.push(args),
    get: async ({ data }) => summary(data().case_id),
    getApiCasePublicationReviewBatch: async (ids) => ({ code: 200, data: (await Promise.allSettled(
      ids.map(id => state.get({ data: () => ({ case_id: id }) })),
    )).flatMap(result => result.status === 'fulfilled' ? [result.value.data] : []) }),
  }
  const names = Object.keys(state)
  const create = () => new Function(...names, `let requestVersion = 0; let active = true, disposed = false; ${functions}; return { open, selectRows, publishSelected, reload, close, invalidate, onReviewVisibilityChange, openCaseDetail, openConfiguration, setRowReview }`)(...names.map((key) => state[key]))
  return { state, calls, emitted, create }
}

test('review selection excludes blocked rows and clears acknowledgment', () => {
  const { state, create } = setup()
  state.acknowledged.value = true
  create().selectRows([1, 2])
  assert.deepEqual(state.selectedIds.value, [1])
  assert.equal(state.acknowledged.value, false)
})

test('batch eligibility warning explains the condition without listing case names', () => {
  const source = read('src/views/apitest/case/index.vue')
  assert.match(source, /prepublicationActionWarning\(selectedRows, action\)/)
  assert.doesNotMatch(source, /以下用例不符合操作条件/)
})

test('batch warnings distinguish state, ownership, mixed selection and revert', () => {
  const page = parse(read('src/views/apitest/case/index.vue')).descriptor.scriptSetup.content
  const ast = ts.createSourceFile('case.ts', page, ts.ScriptTarget.Latest, true)
  const fn = ast.statements.find(node => ts.isFunctionDeclaration(node) && node.name.text === 'prepublicationActionWarning')
  const code = ts.transpileModule(fn.getText(ast), { compilerOptions: { target: ts.ScriptTarget.ES2022 } }).outputText
  const warn = new Function(code + ';return prepublicationActionWarning')()
  const row = { publication_status: 'prepublished', prepublished_release_id: 1, is_product_owner: true }
  assert.equal(warn([row], 'publish'), '')
  assert.match(warn([{ ...row, is_product_owner: false }], 'publish'), /请联系产品负责人/)
  assert.equal(warn([{ ...row, publication_status: 'published' }], 'revert'), '包含已发布用例，请使用取消发布')
  assert.equal(warn([{ ...row, publication_status: 'unpublished' }], 'revert'), '包含未发布用例，无需重复退回')
  assert.equal(warn([{ ...row, publication_status: 'published' }, { ...row, publication_status: 'published' },
    { ...row, publication_status: 'unpublished' }], 'publish'), '包含已发布用例，无需重复发布；包含未发布用例，请先提交预发布')
})

test('review warnings use authoritative candidate eligibility reasons and deduplicate them', async () => {
  const { state, calls, create } = setup()
  state.get = async ({ data }) => {
    const response = summary(data().case_id)
    response.data.eligibility_reasons = ['预发布版本执行失败，请执行通过后再发布']
    return response
  }
  await create().reload()
  assert.deepEqual(calls, [{ warning: '预发布版本执行失败，请执行通过后再发布' }])
})

test('single and batch publication only publish checked eligible rows', async () => {
  for (const domain of ['api', 'ui', 'pytest']) {
    const { state, calls, emitted, create } = setup()
    state.domain.value = domain
    state.selectedIds.value = [1, 2]
    state.acknowledged.value = true
    await create().publishSelected()
    assert.deepEqual(calls, domain === 'api' ? [[1]] : [1])
    assert.deepEqual(emitted, [['published', [1]]])
    assert.equal(state.rows.value[2].published, undefined)
  }
})

test('API approval shows the returned version and leaves the review panel open', async () => {
  const { state, emitted, create } = setup()
  state.rows.value = [{ id: 1, release_id: 101, publication_status: 'prepublished', reviewConfirmed: true, expected_update_time: versionTime }]
  state.selectedIds.value = [1]
  state.acknowledged.value = true
  state.approveApiCasePrepublicationBatch = async () => ({ code: 200, data: [{ case_id: 1, release_id: 101, version_no: 4 }] })

  await create().publishSelected()

  assert.equal(state.rows.value[0].publication_status, 'published')
  assert.equal(state.rows.value[0].publishedVersion, 4)
  assert.deepEqual(emitted, [['published', [1]]])
  assert.equal(state.visible.value, true)
})

test('no acknowledgment, loading and duplicate submission never publish', async () => {
  for (const [field, value] of [['acknowledged', false], ['loading', true], ['publishing', true]]) {
    const { state, calls, create } = setup()
    state.selectedIds.value = [1]
    state.acknowledged.value = true
    state[field].value = value
    await create().publishSelected()
    assert.deepEqual(calls, [])
  }
})

test('API submits the selection in one request and a rejected batch changes no rows', async () => {
  const { state, calls, emitted, create } = setup()
  state.displayRows.value[1].disabled = false
  state.selectedIds.value = [1, 2]
  state.acknowledged.value = true
  state.approveApiCasePrepublicationBatch = async (items) => {
    calls.push(items.map(({ case_id, release_id }) => [case_id, release_id]))
    throw new Error('整批发布未提交。用例 #2：状态已变化')
  }
  await create().publishSelected()
  assert.deepEqual(calls, [[[1, 101], [2, 102]], { error: '整批发布未提交。用例 #2：状态已变化' }])
  assert.deepEqual(emitted, [])
  assert.ok(state.rows.value.every(row => !row.published))
  assert.deepEqual(state.selectedIds.value, [1, 2])
  assert.equal(state.acknowledged.value, false)
  assert.equal(state.visible.value, true)
})

test('loading summaries never preselects rows, and failures fail closed', async () => {
  const { state, create } = setup()
  state.selectedIds.value = [1]
  state.acknowledged.value = true
  state.get = async ({ data }) => { if (data().case_id === 2) throw new Error('failed'); return summary(data().case_id) }
  await create().reload()
  assert.deepEqual(state.selectedIds.value, [])
  assert.equal(state.acknowledged.value, false)
  assert.match(state.rows.value[1].error, /不能发布/)
  assert.equal(state.loading.value, false)
})

test('opening API review loads one batch and preserves the requested order and missing rows', async () => {
  const { state, calls, create } = setup()
  state.getApiCasePublicationReviewBatch = async ids => {
    calls.push(ids)
    return { code: 200, data: [summary(3).data, summary(1).data] }
  }
  await create().open('api', [1, 2, 3, 1])
  assert.deepEqual(calls, [[1, 2, 3]])
  assert.deepEqual(state.rows.value.map(row => row.id), [1, 2, 3])
  assert.deepEqual(state.rows.value.map(row => Boolean(row.loadFailed)), [false, true, false])
  assert.deepEqual(state.rows.value.map(row => row.release_id), [101, undefined, 103])
})

test('large review scrolls all cases without pagination and preserves selection', () => {
  assert.match(source, /<BaseSidePanel/)
  assert.match(source, /:width="1440"/)
  assert.match(source, /:data="displayRows"/)
  assert.match(source, /:pagination="false"/)
  assert.match(source, /y: '100%'/)
  assert.match(source, /__table \{ flex: 1; min-height: 0;/)
  assert.doesNotMatch(source, /62vh/)
  assert.match(source, /<TableHeader/)
  assert.doesNotMatch(source, /TableFooter|pagedRows|currentPage|changePage/)
  assert.doesNotMatch(source, /刷新内容|@click="reload"/)
  assert.match(source, /<MangoTableActions/)
  assert.match(source, /<ExecutionSceneTagGrid :values="record.scenario_tags"/)
  assert.match(source, /<a-tag :color="enumStore.status_colors\?\.\[record.status\]" size="small"/)
  assert.match(source, /onlyCurrent: false/)
  const { state, create } = setup()
  const rows = Array.from({ length: 125 }, (_, index) => ({ id: index + 1 }))
  state.rows.value = rows
  state.displayRows.value = rows
  const actions = create()
  actions.selectRows([1, 20])
  assert.deepEqual(state.selectedIds.value, [1, 20])
  actions.selectRows([1, 20, 101, 120])
  assert.deepEqual(state.selectedIds.value, [1, 20, 101, 120])
})

test('publication review fits all fields inside the drawer without a forced wide canvas', () => {
  assert.match(source, /:scroll="\{ x: '100%', y: '100%' \}"/)
  assert.doesNotMatch(source, /x: 1280/)
  const columnsNode = file.statements.filter(ts.isVariableStatement)
    .flatMap(node => [...node.declarationList.declarations])
    .find(node => node.name.getText(file) === 'reviewColumns')
  const code = ts.transpileModule(`const reviewColumns = ${columnsNode.initializer.getText(file)}`, {
    compilerOptions: { target: ts.ScriptTarget.ES2022 },
  }).outputText
  const columns = new Function(code + ';return reviewColumns')()
  assert.deepEqual(columns.filter(column => !column.width).map(column => column.title), ['用例'])
  assert.ok(columns.every(column => column.width == null || typeof column.width === 'number'))
  assert.deepEqual(columns.slice(1).map(column => column.width), [72, 112, 88, 156, 156, 260, 88, 160])
  assert.equal(columns.find(column => column.title === '负责人').align, 'center')
  assert.equal(columns.at(-1).width, 160)
  assert.match(source, /\.mango-publication-review__muted\s*\{[^}]*white-space: normal/)
})

test('Arco table shows human review requirements without expanding configuration content', () => {
  assert.match(source, /:columns="reviewColumns"/)
  assert.match(source, /\{ title: '审核要求', slotName: 'requirements', width: 260 \}/)
  assert.doesNotMatch(source, /<a-table-column/)
  assert.match(source, /reviewRequirements\(record.scenario_tags\)/)
  assert.doesNotMatch(source, /expand-row|record.configuration_items|record.step_details/)
  assert.doesNotMatch(source, /blocking_reasons|未发现静态规则|需人工核查，展开查看说明/)
})

test('actual Arco renderer shows case, owner and review requirements for 125 cases', async () => {
  const columnsNode = file.statements.filter(ts.isVariableStatement)
    .flatMap((node) => [...node.declarationList.declarations])
    .find((node) => node.name.getText(file) === 'reviewColumns')
  const columnsScript = ts.transpileModule(`const reviewColumns = ${columnsNode.initializer.getText(file)}`, {
    compilerOptions: { target: ts.ScriptTarget.ES2022 },
  }).outputText
  const reviewColumns = new Function(columnsScript + ';return reviewColumns')()
  assert.deepEqual(reviewColumns.slice(0, 4).map(column => column.title), ['用例', '负责人', '发布状态', '执行结果'])
  const row = { id: 29, name: 'Example Case', owner: 'Case owner', product: 'Example Product', module: 'Module',
    status: 1, publication_status: 'prepublished', scenario_tags: ['production_regression'], description: 'Create and query item', eligibility_reasons: [],
    sql_count: 1, factory_count: 7,
    configuration_items: [{ label: '前置 SQL', content: 'select id from example_table' }],
    step_details: [{ title: 'POST /products', lines: ['Scenario: create succeeds'] }] }
  const reviewRows = [row, ...Array.from({ length: 124 }, (_, index) => ({ ...row, id: index + 100, name: `Pagination Case ${index + 100}` }))]
  Object.assign(reviewRows[1], { publication_status: 'published', publishedVersion: 4 })
  const context = { visible: true, domain: 'api', rows: reviewRows, displayRows: reviewRows,
    reviewColumns, reviewRequirements, reviewRequirementParts,
    detailVisible: false, detailCaseId: null, canViewDetails: true, detailComponents: {}, allSelectedReviewed: false, allPublished: false,
    loading: false, publishing: false, selectedIds: [], permissionKey: 'api.case:change',
    canPublish: true, acknowledged: false, enumStore: { task_status: [], api_case_scenario_tag: [], environment_type: [] },
    enumTitle: (_, value) => String(value), close() {}, onReviewVisibilityChange() {}, selectRows() {}, reload() {}, openCaseDetail() {}, publishSelected() {} }
  const app = Vue.createSSRApp({ setup: () => context, render: Vue.compile(descriptor.template.content) })
  for (const name of ['Table', 'Button', 'Switch', 'Checkbox', 'Space', 'Tag']) app.component('A' + name, Arco[name])
  app.component('ExecutionSceneTagGrid', { render: () => Vue.h('span') })
  app.component('CaseExecutionConfigurationTags', CaseExecutionConfigurationTags)
  app.component('CaseExecutionConfigurationTitle', { render: () => Vue.h('span', '执行配置') })
  app.component('ApiCaseConfigurationDrawer', { render: () => null })
  app.component('MangoTableActions', { render: () => Vue.h('button', '查看详情') })
  app.component('TableHeader', { setup(_, { slots }) { return () => Vue.h('header', slots['header-extra']?.()) } })
  app.component('BaseSidePanel', { setup(_, { slots }) { return () => Vue.h('section', [slots.default?.(), slots['footer-buttons']?.()]) } })
  app.directive('permission', { getSSRProps: () => ({}) })
  const html = await renderToString(app)
  for (const text of ['Example Case', 'Case owner', '发布状态', '预发布', '已发布 V4', '执行配置', 'SQL 1', '数据工厂 7', '无 SQL、数据工厂', '失败也清理', '查看详情']) {
    assert.ok(html.includes(text), `Missing rendered review content: ${text}`)
  }
  assert.ok(html.includes('Pagination Case 118'))
  assert.ok(html.includes('Pagination Case 223'), 'The last of 125 cases should be available without pagination')
})

test('review configuration opens the drawer without local role filtering', () => {
  const { state, calls, create } = setup()
  const row = { id: 29, name: 'Example', sql_count: 1, factory_count: 7,
    configuration_details: [{ kind: 'sql', location: '用例 / 前置 SQL', enabled: null, configuration: { sql: 'select 1' } }] }
  state.rows.value = [row]
  create().openConfiguration(row)
  assert.equal(calls.length, 1)
  assert.equal(calls[0][1], undefined)
  assert.deepEqual(calls[0][0].items, row.configuration_details)
  state.permissions.hasPermission = () => false
  create().openConfiguration(row)
  assert.equal(calls.length, 2)
  state.permissions.hasPermission = () => true
  state.rows.value = [{ ...row, configuration_details: undefined }]
  create().openConfiguration(row)
  assert.equal(calls.length, 2)
})

test('scene-based requirements are deduplicated and remain reminders, not automatic verdicts', () => {
  assert.equal(reviewRequirements(undefined).length, 1)
  assert.equal(reviewRequirements(['production_inspection', 'production_inspection']).length, 2)
  assert.ok(reviewRequirements(['production_inspection']).some((text) => text.includes('只读')))
  assert.ok(reviewRequirements(['production_regression']).some((text) => text.includes('失败也清理')))
  const both = reviewRequirements(['production_inspection', 'production_regression'])
  assert.equal(both.length, 4)
  assert.ok(both.some((text) => text.includes('标签是否准确')))
  assert.equal(both.filter((text) => text.includes('SQL')).length, 1)
})

test('requirement emphasis highlights only key phrases and preserves the complete text', () => {
  for (const text of [...reviewRequirements(['production_regression']), ...reviewRequirements(['production_inspection']), ...reviewRequirements([])]) {
    const parts = reviewRequirementParts(text)
    assert.equal(parts.map((part) => part.text).join(''), text)
    assert.ok(parts.some((part) => part.emphasis))
  }
  assert.deepEqual(reviewRequirementParts('确认无 SQL、数据工厂配置。').filter((part) => part.emphasis).map((part) => part.text), ['无 SQL、数据工厂'])
  assert.doesNotMatch(source, /v-html/)
  assert.match(source, /__emphasis \{ color: var\(--m-danger\)/)
})

test('details reuse embedded case pages without local role filtering', () => {
  for (const domain of ['api', 'ui', 'pytest']) {
    const { state, calls, create } = setup()
    state.domain.value = domain
    state.rows.value = [{ id: 29, name: 'Case 29' }, { id: 30, name: 'Case 30' }]
    create().openCaseDetail(29)
    assert.equal(state.detailVisible.value, true)
    assert.equal(state.detailCaseId.value, 29)
    assert.deepEqual(calls, [])
    state.selectedIds.value = [29]
    assert.equal(state.acknowledged.value, false)
    state.permissions.hasPermission = () => false
    create().openCaseDetail(30)
    assert.equal(state.detailCaseId.value, 30)
    assert.deepEqual(state.selectedIds.value, [29])
  }
  assert.doesNotMatch(source, /hasPermission|v-permission|permission:/)
  assert.doesNotMatch(source, /window.open|router.resolve/)
  assert.match(source, /mode="page"/)
  assert.match(source, /:visible="detailVisible" title="用例详情" width="calc\(92vw - 150px\)"/)
  assert.match(source, /embedded :case-id="detailCaseId"/)
  assert.match(read('src/views/pytest/case/index.vue'), /optionalCaseId\(props.caseId \?\? route.query.id\)/)
  assert.match(read('src/views/pytest/case/index.vue'), /preferredCaseId \?\? selectedExplorerFileNode.value\?\.case_id \?\? linkedCaseId.value/)
  assert.match(read('src/views/apitest/case/details/components/ApiCaseVersionPanel.vue'), /if \(prepublishedRevision.value\) await selectRevision\(prepublishedRevision.value\)/)
})

test('every single approval entry and API batch approval opens the same review component', () => {
  for (const domain of ['apitest', 'uitest', 'pytest']) {
    const page = read(`src/views/${domain}/case/index.vue`)
    assert.match(page, /<CasePublicationReviewModal/)
    assert.match(page, /publicationReviewRef.value\?\.open/)
  }
  assert.match(read('src/views/apitest/case/index.vue'), /open\(\s*'api',\s*selectedRows.map/)
  assert.match(read('src/views/apitest/case/index.vue'), /@click="batchUpdatePrepublication\('publish'\)"/)
  assert.match(read('src/views/apitest/case/details/components/ApiCaseVersionPanel.vue'), /publicationReviewRef.value\?\.open/)
  assert.doesNotMatch(source, /v-permission/)
  assert.match(source, /v-model="acknowledged"/)
  assert.match(source, /<a-switch :model-value="record.reviewConfirmed === true"/)
  assert.match(source, /<a-switch\s/)
  assert.doesNotMatch(source, /<a-switch[^>]*\bsize=/)
  assert.match(source, /<a-checkbox[^>]*v-model="acknowledged"/)
})

test('production cases start unreviewed, other cases start confirmed, and each selected case must be confirmed', async () => {
  const { state, calls, create } = setup()
  state.get = async ({ data }) => ({ ...summary(data().case_id), data: { ...summary(data().case_id).data,
    scenario_tags: data().case_id === 1 ? ['production_inspection'] : data().case_id === 2 ? ['production_regression'] : ['routine_regression'] } })
  const actions = create()
  await actions.reload()
  assert.deepEqual(state.rows.value.map((row) => row.reviewConfirmed), [false, false, true])
  state.displayRows.value = state.rows.value
  state.selectedIds.value = [1, 3]
  state.acknowledged.value = true
  await actions.publishSelected()
  assert.deepEqual(calls, [])
  actions.setRowReview(1, true)
  assert.equal(state.acknowledged.value, false)
  assert.equal(state.rows.value[1].reviewConfirmed, false)
  assert.equal(state.rows.value[0].reviewConfirmed, true)
  state.acknowledged.value = true
  await actions.publishSelected()
  assert.deepEqual(calls, [[1, 3]])
  await actions.reload()
  assert.equal(state.rows.value[0].reviewConfirmed, false)
})

test('review has a compact action column and the Pytest explorer has no unused table configuration', () => {
  assert.match(source, /title: '操作', slotName: 'actions', width: 160/)
  assert.match(read('src/views/apitest/case/details/config.ts'), /title: '操作',[\s\S]*?width: 160/)
  assert.match(read('src/views/apitest/case/details/components/ApiCaseAssertionPanel.vue'), /title="操作" :width="160"/)
  assert.doesNotMatch(read('src/views/pytest/case/config.ts'), /tableColumns|useTable\(/)
  assert.match(read('src/views/pytest/case/index.vue'), /data-navigation-layout="explorer"/)
})

test('context invalidation stops the remaining approval queue and keeps its physical lock until the active request ends', async () => {
  const { state, calls, emitted, create } = setup()
  let finish
  state.selectedIds.value = [1, 3]; state.acknowledged.value = true
  state.approveApiCasePrepublicationBatch = items => {
    calls.push(items.map(item => item.case_id))
    return new Promise(resolve => { finish = resolve })
  }
  const actions = create(), task = actions.publishSelected()
  assert.equal(state.publishing.value, true); actions.invalidate()
  assert.equal(state.visible.value, false); assert.equal(state.publishing.value, true)
  await actions.open('pytest', [9]); assert.equal(state.visible.value, false)
  finish(); await task
  assert.deepEqual(calls, [[1, 3]]); assert.deepEqual(emitted, []); assert.deepEqual(state.rows.value, []); assert.equal(state.publishing.value, false)
})

test('drawer close state is synchronized and review can reopen repeatedly for every domain', async () => {
  assert.match(source, /@update:visible="onReviewVisibilityChange"/)
  for (const domain of ['api', 'ui', 'pytest']) {
    const { state, create } = setup()
    const actions = create()
    for (let attempt = 0; attempt < 3; attempt++) {
      await actions.open(domain, [1, 3])
      assert.equal(state.visible.value, true)
      state.selectedIds.value = [1]
      state.acknowledged.value = true
      state.detailVisible.value = true
      actions.onReviewVisibilityChange(false)
      assert.equal(state.visible.value, false)
      assert.equal(state.detailVisible.value, false)
      assert.deepEqual(state.selectedIds.value, [])
      assert.equal(state.acknowledged.value, false)
    }
  }
})

test('API batch review rejects mixed states before passing IDs into the drawer', () => {
  const page = parse(read('src/views/apitest/case/index.vue')).descriptor.scriptSetup.content
  const ast = ts.createSourceFile('case.ts', page, ts.ScriptTarget.Latest, true)
  const code = ast.statements.filter((node) => ts.isFunctionDeclaration(node) &&
    ['batchUpdatePrepublication', 'canApproveCasePrepublication', 'prepublicationActionWarning'].includes(node.name.text))
    .map((node) => ts.transpileModule(node.getText(ast), { compilerOptions: { target: ts.ScriptTarget.ES2022 } }).outputText).join('\n')
  for (const status of ['published', 'unpublished', 'draft_changed', null]) {
    const opened = [], warnings = []
    const dataList = [{ id: 29, name: 'Valid', publication_status: 'prepublished', prepublished_release_id: 7, is_product_owner: true },
      { id: 30, name: 'Invalid', publication_status: status, prepublished_release_id: 8, is_product_owner: true }]
    const invoke = new Function('publicationActionCaseId', 'batchPublicationAction', 'selectedRowKeys', 'table', 'Message', 'publicationReviewRef',
      'let pageVersion = 0;' + code + ';return batchUpdatePrepublication')({ value: null }, { value: null }, { value: [29, 30] }, { dataList },
      { warning: (message) => warnings.push(message) }, { value: { open: (...args) => opened.push(args) } })
    invoke('publish')
    assert.deepEqual(opened, [])
    assert.equal(warnings[0], status === 'published' ? '包含已发布用例，无需重复发布'
      : status === 'unpublished' ? '包含未发布用例，请先提交预发布'
      : '预发布版本信息异常，请刷新后重试')
    dataList[1].publication_status = 'prepublished'
    invoke('publish')
    assert.deepEqual(opened, [['api', [29, 30]]])
  }
})

test('fresh review responses reject cases whose publication status changed', async () => {
  const { state, create } = setup()
  state.get = async ({ data }) => ({ ...summary(data().case_id), data: { ...summary(data().case_id).data, publication_status: 'published' } })
  await create().reload()
  assert.ok(state.rows.value.every((row) => row.eligibility_reasons.includes('当前不是预发布状态，不能发布')))
})

test('API case publication labels never combine published and prepublished states', () => {
  const code = ts.transpileModule(read('src/views/apitest/case/utils/api-case-version.ts'), {
    compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.CommonJS },
  }).outputText
  const exports = {}
  new Function('exports', code)(exports)
  assert.equal(exports.getApiCasePublicationMeta('prepublished', 'V3', 4).label, '预发布 #4')
  assert.equal(exports.getApiCasePublicationMeta('published', 'V3').label, '已发布 V3')
  assert.equal(exports.getApiCasePublicationMeta('unpublished', null).label, '编辑态')
  assert.equal(exports.getApiCasePublicationMeta('published', 'V3', null,
    [{ value: 'published', label: '枚举发布标签' }]).label, '枚举发布标签 V3')
  assert.doesNotMatch(read('src/types/apitest/case-version.ts'), /draft_changed/)
})

test('review summary boundary validates status/counts/IDs and omits non-display fields', () => {
  const input = summary(1)
  input.data.extra = { internal: true }
  input.data.revision_id = 0
  input.data.configuration_details = [{ kind: 'sql', location: '前置', enabled: false, configuration: { sql: 'select 1', zero: 0 } }]
  const parsed = readPublicationReview(input, 1)
  assert.equal(parsed.revision_id, 0)
  assert.equal(parsed.sql_count, 0)
  assert.equal(parsed.extra, undefined)
  assert.equal(parsed.configuration_details[0].enabled, false)
  assert.equal(parsed.configuration_details[0].configuration.zero, 0)
  parsed.scenario_tags.push('routine_regression')
  assert.deepEqual(input.data.scenario_tags, [])
  for (const invalid of [
    { ...summary(1), code: 500 }, { code: 200, data: {} }, summary(2),
    { code: 200, data: { ...summary(1).data, status: false } },
    { code: 200, data: { ...summary(1).data, sql_count: false } },
    { code: 200, data: { ...summary(1).data, eligibility_reasons: [false] } },
    { code: 200, data: { ...summary(1).data, publication_status: 'unknown' } },
    { code: 200, data: { ...summary(1).data, configuration_details: [{}] } },
  ]) assert.throws(() => readPublicationReview(invalid, 1))
  assert.equal(readPublicationReview(summary(1), 1).configuration_details, undefined)
  assert.equal(rules.publicationReviewEnumTitle([{ value: 0, label: '失败' }], 0), '失败')
  assert.equal(rules.publicationReviewEnumTitle({}, {}), '-')
})

test('publication must receive a successful HTTP envelope before marking rows published', async () => {
  for (const response of [undefined, false, { code: 500 }, { data: {} },
    { code: 200, data: [{ case_id: 1, release_id: 101, version_no: 2 }] }]) {
    const { state, calls, emitted, create } = setup()
    state.selectedIds.value = [1, 3]
    state.acknowledged.value = true
    state.approveApiCasePrepublicationBatch = async () => response
    await create().publishSelected()
    assert.ok(state.rows.value.every(row => !row.published))
    assert.match(calls[0].error, /未能确认整批发布结果/)
    assert.equal(state.publishing.value, false)
    assert.deepEqual(emitted, [])
  }
})

test('approval selection deduplicates numeric keys and stale configuration events use current row only', async () => {
  const { state, calls, create } = setup(), actions = create()
  actions.selectRows([1, '1', 3, '3'])
  assert.deepEqual(state.selectedIds.value, [1, 3])
  const current = { id: 1, name: 'current', sql_count: 0, factory_count: 0, configuration_details: [] }
  state.rows.value = [current]
  actions.openConfiguration({ ...current, name: 'old', configuration_details: [{ kind: 'sql' }] })
  assert.equal(calls[0][0].name, 'current')
  assert.deepEqual(calls[0][0].items, [])
  actions.openConfiguration({ ...current, id: 99 })
  assert.equal(calls.length, 1)
})
