import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import ts from 'typescript'
import { computed, ref } from 'vue'
import { parse, compileScript, compileTemplate } from '@vue/compiler-sfc'

const filename = 'src/components/feedback/AssertionResult.vue'
const source = fs.readFileSync(filename, 'utf8')
const page = fs.readFileSync('src/views/apitest/case/details/index.vue', 'utf8')
const assertionState = ts.transpileModule(
  source.slice(source.indexOf('  const assertionRows ='), source.indexOf('  const displayValueMaxLength')),
  { compilerOptions: { target: ts.ScriptTarget.ES2020 } },
).outputText
const rows = [
  {source_type: 'jsonpath', status: 0, group_name: 'or', group_logic: 'OR', group_result: true},
  {source_type: 'jsonpath', status: 1, group_name: 'or', group_logic: 'OR', group_result: true},
  {source_type: 'assertion_group', status: 1, group_name: 'or'},
]
test('failure filter shows complete failed groups and excludes passed OR groups and summaries', () => {
  const failing = [
    { status: 1, group_name: 'and', group_logic: 'AND', group_result: false },
    { status: 0, group_name: 'and', group_logic: 'AND', group_result: false },
    { status: 1, group_name: 'archived-and', group_logic: 'AND' },
    { status: 0, group_name: 'archived-and', group_logic: 'AND' },
    { status: 1, group_name: 'summary-only', group_logic: 'AND' },
    { status: 0 },
  ]
  const data = [...rows, ...failing, { status: 0, group_name: 'summary-only', source_type: 'assertion_group' },
    { status: 0, group_name: 'archived-or', group_logic: 'OR' },
    { status: 1, group_name: 'archived-or', group_logic: 'OR' }, { status: 1 }]
  const state = new Function('props', 'computed', 'ref', assertionState + '; return {assertionData, onlyFailed, visibleAssertions}')({data}, computed, ref)
  assert.equal(state.assertionData.value.length, data.length - 2)
  state.onlyFailed.value = true
  assert.deepEqual(state.visibleAssertions.value, failing)
  state.onlyFailed.value = false
  assert.deepEqual(state.visibleAssertions.value, state.assertionData.value)
  assert.equal(rows.length, 3)
  assert.equal(rows[0].group_result, true)
})
test('scenario badge counts exclude summaries for archived and one-click verification results', () => {
  const code = page.slice(page.indexOf('  function getAssertionResultData('), page.indexOf('  function getCallbackAssertionResults('))
  const read = new Function(ts.transpileModule(code, {}).outputText + '; return getAssertionResultData')()
  assert.equal(read({result_data: {ass: rows}}).length, 2)
  assert.equal(read({__assertion_verify_result: rows}).length, 2)
  assert.deepEqual(read({}), [])
})
test('group colors stay identical across pass/fail rows and failure filtering', () => {
  const data = [...rows, {source_type: 'jsonpath', status: 1, group_name: 'other'}]
  const state = new Function('props', 'computed', 'ref', assertionState + '; return {groupTones, onlyFailed}')({data}, computed, ref)
  assert.equal(state.groupTones.value.get('or'), 0)
  assert.equal(state.groupTones.value.get('other'), 1)
  state.onlyFailed.value = true
  assert.equal(state.groupTones.value.get('other'), 1)
  assert.equal((source.match(/:data-group-tone=/g) || []).length, 2)
  assert.match(source, /item--pass \{ background: color-mix\(in srgb, var\(--m-success\)/)
  assert.match(source, /item--fail \{ background: color-mix\(in srgb, var\(--m-danger\)/)
})
test('assertion result component compiles', () => {
  const {descriptor} = parse(source, {filename})
  const script = compileScript(descriptor, {id: 'assertion-summary'})
  assert.deepEqual(compileTemplate({source: descriptor.template.content, filename, id: 'assertion-summary', compilerOptions: {bindingMetadata: script.bindings}}).errors, [])
})
test('ungrouped assertions show the same success and failure colors as grouped assertions', () => {
  const {rowStatusClass} = new Function('props', 'computed', 'ref', assertionState + '; return {rowStatusClass}')({data: []}, computed, ref)
  for (const group_name of [undefined, null, '', '   ', 'group']) {
    for (const status of [1, '1']) assert.equal(rowStatusClass({group_name, status}), 'mango-assertion-grid__item--pass')
    for (const status of [0, '0']) assert.equal(rowStatusClass({group_name, status}), 'mango-assertion-grid__item--fail')
  }
})
test('at least 50 groups receive unique theme-derived hues without cycling', () => {
  const data = Array.from({length: 50}, (_, index) => ({source_type: 'jsonpath', group_name: `group-${index}`, status: index % 2}))
  const state = new Function('props', 'computed', 'ref', assertionState + '; return {groupStyle, onlyFailed}')({data}, computed, ref)
  const hues = data.map(item => state.groupStyle(item)['--m-assertion-group-hue'])
  assert.equal(new Set(hues).size, 50)
  assert.equal(state.groupStyle(data[0])['--m-assertion-group-strength'], '24%')
  assert.equal(state.groupStyle(data[1])['--m-assertion-group-strength'], '40%')
  state.onlyFailed.value = true
  assert.deepEqual(data.map(item => state.groupStyle(item)['--m-assertion-group-hue']), hues)
  assert.deepEqual(state.groupStyle({...data[4], status: 0}), state.groupStyle(data[4]))
  assert.equal(state.groupStyle({}), undefined)
  assert.match(source, /oklch\(from var\(--m-primary\)/)
})
