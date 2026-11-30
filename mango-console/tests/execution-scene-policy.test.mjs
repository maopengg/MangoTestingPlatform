import test from 'node:test'
import assert from 'node:assert/strict'
import path from 'node:path'
import { readFileSync } from 'node:fs'
import { reactive, nextTick } from 'vue'
import ts from 'typescript'
import { parse, compileScript, compileTemplate } from '@vue/compiler-sfc'
import { harness } from './helpers/case-details-harness.mjs'
import { loadModule } from './helpers/auth-config-harness.mjs'

const rules = {
  exclusive_tags: ['stability_monitoring', 'temporary_validation', 'performance_test', 'effectiveness_test'],
  exclusive_pairs: [['production_inspection', 'production_regression']],
  description: '执行场景组合说明',
}
const keys = ['routine_regression', 'release_verification', 'smoke_verification', 'data_verification',
  'production_inspection', 'production_regression', ...rules.exclusive_tags]
const component = path.resolve('src/components/business/execution/ExecutionSceneSelect.vue')
function selector(tags) {
  const store = reactive({ execution_scene_constraints: rules,
    api_case_scenario_tag: keys.map(key => ({ value: key, label: key })) })
  const h = harness('ExecutionSceneSelect', 'sceneOptions,conflictText,rules', { filename: component,
    props: { modelValue: tags, options: store.api_case_scenario_tag },
    modules: { '@/store/modules/get-enum': { useEnum: () => store } },
  })
  return { ...h, store }
}

test('all 1024 combinations match the agreed exclusivity matrix', () => {
  const h = selector([]), { executionSceneConflict } = h.load('../../../../components/business/execution/execution-scene-policy.ts')
  for (let mask = 0; mask < 2 ** keys.length; mask++) {
    const selected = keys.filter((_, index) => mask & (1 << index))
    const expected = (selected.length > 1 && selected.some(key => rules.exclusive_tags.includes(key))) ||
      ['production_inspection', 'production_regression'].every(key => selected.includes(key))
    assert.equal(executionSceneConflict(selected, rules).length > 0, expected, selected.join(','))
  }
  h.close()
})

test('regular tags can combine with either production tag, not both', async () => {
  const h = selector(['routine_regression'])
  const disabled = key => h.sceneOptions.value.find(option => option.value === key).disabled
  assert.equal(Boolean(disabled('production_inspection')), false)
  assert.equal(Boolean(disabled('production_regression')), false)
  h.props.modelValue = ['routine_regression', 'production_inspection']
  await nextTick()
  assert.equal(Boolean(disabled('production_regression')), true)
  assert.equal(h.conflictText.value, '')
  h.close()
})

test('existing conflicting selections remain visible and removable without silent mutation', async () => {
  const values = ['routine_regression', 'temporary_validation'], h = selector(values)
  assert.ok(h.conflictText.value)
  assert.ok(h.sceneOptions.value.filter(option => values.includes(option.value)).every(option => !option.disabled))
  assert.deepEqual(h.props.modelValue, values)
  h.props.modelValue = ['routine_regression']
  await nextTick()
  assert.equal(h.conflictText.value, '')
  h.props.modelValue = null
  await nextTick()
  assert.equal(h.conflictText.value, '')
  h.close()
})

test('case selector reacts to metadata changes', async () => {
  const h = selector([])
  h.store.execution_scene_constraints = { ...rules, exclusive_tags: [...rules.exclusive_tags, 'smoke_verification'] }
  h.props.modelValue = ['smoke_verification']
  await nextTick()
  assert.equal(h.sceneOptions.value.find(option => option.value === 'routine_regression').disabled, true)
  h.close()
})

test('missing or malformed policy does not reuse stale rules', () => {
  const h = selector([]), { readExecutionSceneConstraints } = h.load('../../../../components/business/execution/execution-scene-policy.ts')
  assert.equal(readExecutionSceneConstraints(undefined), null)
  assert.equal(readExecutionSceneConstraints({ ...rules, exclusive_pairs: [['one']] }), null)
  assert.equal(readExecutionSceneConstraints({ ...rules, exclusive_tags: [1] }), null)
  assert.deepEqual(readExecutionSceneConstraints(rules), rules)
  h.close()
})

test('all modified selectors compile and search filters stay unconstrained', () => {
  const files = ['components/business/execution/ExecutionSceneSelect.vue',
    ...['apitest/case/components/ApiCaseMetadataEditor.vue', 'uitest/case/components/UiCaseMetadataEditor.vue',
      'pytest/case/components/PytestCaseEditor.vue', 'pytest/case/components/PytestCaseBatchEditor.vue',
      'functional-test/case-library/components/CaseEditor.vue'].map(file => 'views/' + file)]
  for (const file of files) {
    const source = readFileSync(path.resolve('src', file), 'utf8'), { descriptor, errors } = parse(source)
    assert.deepEqual(errors, [], file)
    const script = compileScript(descriptor, { id: file })
    const template = compileTemplate({ source: descriptor.template.content, filename: file, id: file,
      compilerOptions: { bindingMetadata: script.bindings } })
    assert.deepEqual(template.errors, [], file)
  }
  const filter = readFileSync('src/views/apitest/case/components/ApiCaseSearchFilters.vue', 'utf8')
  assert.ok(!filter.includes('ExecutionSceneSelect'))
  for (const file of ['TaskEditorDialog', 'TaskGroupEditorDialog', 'TaskGroupTable', 'ModuleFullConfigDrawer']) {
    const task = readFileSync(`src/views/timing/tasks/components/${file}.vue`, 'utf8')
    assert.ok(!task.includes('ExecutionSceneSelect'), file)
  }
})

test('enum store replaces and clears policy metadata', () => {
  const source = readFileSync('src/store/modules/get-enum.ts', 'utf8').replace(/^import .*\n/gm, '')
  const helpers = ts.transpileModule(readFileSync('src/components/business/execution/execution-scene-policy.ts', 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
  }).outputText
  const exports = {}; new Function('exports', helpers)(exports)
  const code = ts.transpileModule(source.replace('export const useEnum', 'const useEnum'), {
    compilerOptions: { target: ts.ScriptTarget.ES2022 },
  }).outputText
  const { readApiOptions } = loadModule('src/api/option-response.ts')
  const options = new Function('defineStore', 'readExecutionSceneConstraints', 'readApiOptions', code + ';return useEnum')(
    (_, value) => value, exports.readExecutionSceneConstraints, readApiOptions)
  const state = options.state()
  options.actions.setEnumData.call(state, { execution_scene_constraints: rules })
  assert.deepEqual(state.execution_scene_constraints, rules)
  options.actions.setEnumData.call(state, {})
  assert.equal(state.execution_scene_constraints, null)
})
