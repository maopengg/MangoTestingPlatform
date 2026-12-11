import assert from 'node:assert/strict'
import fs from 'node:fs'
import test from 'node:test'
import ts from 'typescript'
import { parse } from '@vue/compiler-sfc'
import { harness } from './helpers/case-details-harness.mjs'
import { caseResponse, caseRow, uiCaseHarness } from './helpers/ui-case-list-harness.mjs'

const root = new URL('../', import.meta.url)
const read = (path) => fs.readFileSync(new URL(path, root), 'utf8')

test('API prepublication can be returned directly while approval opens the shared eligibility review', async t => {
  const panel = read('src/views/apitest/case/details/components/ApiCaseVersionPanel.vue')
  const buttons = panel.match(/<a-button\b[\s\S]*?<\/a-button>/g)
  const revert = buttons.find(button => button.includes('@click="revertPrepublication"'))
  const approve = buttons.find(button => button.includes('@click="approvePrepublication"'))
  for (const button of [revert, approve]) {
    assert.match(button, /v-if="selectedRevision\?\.status === 'prepublished'"/)
  }

  const review = [], writes = [], confirmations = []
  const candidate = { id: 42, status: 'prepublished', expected_update_time: '2026-12-09T11:40:00' }
  const state = harness('ApiCaseVersionPanel', 'refresh,selectRevision,approvePrepublication,revertPrepublication,publicationReviewRef', {
    api: {
      getApiCaseVersions: async () => ({ data: [candidate] }),
      revertApiCasePrepublication: async (...args) => writes.push(args),
    },
    Modal: { confirm(options) { confirmations.push(options) } },
  })
  t.after(state.close)
  await state.refresh()
  await state.selectRevision(candidate)
  state.publicationReviewRef.value = { open: (...args) => review.push(args) }
  state.approvePrepublication()
  assert.deepEqual(review, [['api', [1]]])
  assert.deepEqual(writes, [])

  state.revertPrepublication()
  assert.equal(await confirmations[0].onBeforeOk(), true)
  assert.deepEqual(writes, [[1, candidate.expected_update_time]])
})

for (const domain of ['apitest', 'uitest']) {
  test(`${domain} has its publication tabs in the expected order`, () => {
    const config = read(`src/views/${domain}/case/config.ts`)
    const file = ts.createSourceFile('config.ts', config, ts.ScriptTarget.Latest, true)
    let tabs
    for (const statement of file.statements) {
      if (!ts.isVariableStatement(statement)) continue
      for (const declaration of statement.declarationList.declarations) {
        if (declaration.name.getText(file) === 'publicationTabs') {
          tabs = new Function(`return ${declaration.initializer.getText(file)}`)()
        }
      }
    }
    const expected = domain === 'apitest' ? [
      ['all', '全部'], ['unpublished', '编辑态'], ['prepublished', '预发布'], ['published', '已发布'],
    ] : [
      ['all', '全部'], ['published', '已发布'], ['prepublished', '预发布'], ['unpublished', '未发布'],
    ]
    assert.deepEqual(tabs.map((tab) => [tab.key, tab.title]), expected)
    const conditions = config.slice(config.indexOf('export const conditionItems'), config.indexOf('enableMultiSelectSearch(conditionItems)'))
    assert.doesNotMatch(conditions, /key: 'publication_status'/)
    assert.match(read(`src/views/${domain}/case/index.vue`), /<template #tabs>/)
    const { descriptor } = parse(read(`src/views/${domain}/case/index.vue`))
    assert.equal((descriptor.template.content.match(/<TableTabs\b/g) || []).length, 1)
    assert.doesNotMatch(descriptor.template.content, /<template #toolbar>|<a-tabs\b/)
    assert.match(descriptor.template.content, /<TableTabs[^>]*:active-key="activePublicationStatus"[^>]*@tab-click="switchPublicationTab"/)
    assert.match(descriptor.template.content, /<template #extra>/)
  })

  test(`${domain} switching tabs resets pagination and selection and reloads`, async t => {
    if (domain === 'uitest') {
      const state = uiCaseHarness({
        api: { getUiCase: async () => caseResponse([caseRow({ publication_status: 'prepublished' })]) },
      })
      t.after(state.cleanup)
      state.pagination.page = 5
      state.selectedRowKeys.value = [11, 12]
      const invalidated = []
      state.publicationReviewRef.value = { invalidate: () => invalidated.push(true) }
      assert.equal(await state.switchPublicationTab('prepublished'), true)
      assert.equal(state.activePublicationStatus.value, 'prepublished')
      assert.equal(state.pagination.page, 1)
      assert.deepEqual(state.selectedRowKeys.value, [])
      assert.deepEqual(invalidated, [true])
      assert.equal(state.reads.length, 1)
      const [[request, query]] = state.reads
      assert.equal(request, 'getUiCase')
      assert.equal(query.page, 1)
      assert.equal(query.publication_status, 'prepublished')
      assert.equal(state.list.rows.value[0].publication_status, 'prepublished')
      return
    }
    const { descriptor } = parse(read(`src/views/${domain}/case/index.vue`))
    const file = ts.createSourceFile('setup.ts', descriptor.scriptSetup.content, ts.ScriptTarget.Latest, true)
    const declaration = file.statements.find((node) => ts.isFunctionDeclaration(node) && node.name.text === 'switchPublicationTab')
    const source = ts.transpileModule(declaration.getText(file), { compilerOptions: { target: ts.ScriptTarget.ES2022 } }).outputText
    const activePublicationStatus = { value: 'all' }
    const pagination = { page: 5 }
    const selectedRowKeys = { value: [11, 12] }
    const calls = []
    const switchTab = new Function('activePublicationStatus', 'pagination', 'selectedRowKeys', 'doRefresh',
      source + '\nreturn switchPublicationTab')(activePublicationStatus, pagination, selectedRowKeys, (...args) => calls.push(args))
    switchTab('prepublished')
    assert.equal(activePublicationStatus.value, 'prepublished')
    assert.equal(pagination.page, 1)
    assert.deepEqual(selectedRowKeys.value, [])
    assert.deepEqual(calls, [[null, false, true]])
  })
}

test('API tabs filter the effective publication state rather than matching historical versions', () => {
  const source = read('src/views/apitest/case/index.vue')
  assert.match(source, /value.publication_status = activePublicationStatus.value/)
  assert.doesNotMatch(source, /value.version_status = activePublicationStatus.value/)
})

test('UI approval opens the shared review before any publication request is sent', t => {
  const state = uiCaseHarness()
  t.after(state.cleanup)
  const opened = []
  state.publicationReviewRef.value = { open: (...args) => opened.push(args), invalidate() {} }
  const row = caseRow({ id: 42, publication_status: 'prepublished' })
  const approval = state.caseActions(row).find(action => action.label === '通过发布')
  assert.equal(approval.hidden, false)
  approval.onClick()
  assert.deepEqual(opened, [['ui', [row.id]]])
  assert.deepEqual(state.writes, [])
})
