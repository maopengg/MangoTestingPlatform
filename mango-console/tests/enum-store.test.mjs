import { loadModule } from './helpers/auth-config-harness.mjs'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import ts from 'typescript'

test('option responses require value and label and preserve nested IDs and metadata', () => {
  const { readApiOptionResponse, readApiOptions, readProjectOptionResponse } = loadModule('src/api/option-response.ts')
  const data = [{
    value: 0, label: '根节点', children: [{ value: '90071992547409931234', label: '模块', full_path: '根节点 / 模块' }],
  }]
  assert.deepEqual(readApiOptionResponse({ code: 200, data }).data, data)
  assert.equal('key' in readApiOptionResponse({ code: 200, data }).data[0], false)
  assert.throws(() => readApiOptionResponse({ code: 200, data: [{ key: 0, title: '旧选项' }] }), /选项值格式/)
  assert.deepEqual(readProjectOptionResponse({ code: 200, data: [{ value: null, label: '选择项目' }] }).data,
    [{ value: null, label: '选择项目' }])
  const [option] = readApiOptions(data)
  assert.equal(option.value, 0)
  assert.equal(option.children[0].value, '90071992547409931234')
  assert.equal(option.children[0].full_path, '根节点 / 模块')
  assert.throws(() => readApiOptions([{ key: 0, title: '旧选项' }]), /选项值格式/)
})

test('a missing configuration enum invalidates an otherwise populated enum cache', async () => {
  const source = readFileSync(new URL('../src/store/modules/get-enum.ts', import.meta.url), 'utf8')
    .replace(/^import .*\n/gm, '').replace('export const useEnum', 'const useEnum')
  const compiled = ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2022 } }).outputText
  let requests = 0
  let data
  const helpers = ts.transpileModule(readFileSync(new URL('../src/components/business/execution/execution-scene-policy.ts', import.meta.url), 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
  }).outputText
  const exports = {}; new Function('exports', helpers)(exports)
  const options = new Function('defineStore', 'getSystemEnum', 'getSystemEnumShare', 'readExecutionSceneConstraints', 'readApiOptions', compiled + ';return useEnum')(
    (_, config) => config, async () => { requests++; return { data } }, async () => ({ data }), exports.readExecutionSceneConstraints,
    loadModule('src/api/option-response.ts').readApiOptions,
  )
  const state = options.state()
  for (const [key, value] of Object.entries(state)) {
    if (Array.isArray(value)) state[key] = [{ value: 'example', label: '示例' }]
  }
  for (const [key, action] of Object.entries(options.actions)) state[key] = action.bind(state)
  data = { ...Object.fromEntries(Object.entries(state).filter(([, value]) => Array.isArray(value))
      ),
    api_case_configuration_filter: [{ value: 'has_sql', label: '有 SQL' }],
    execution_scene_constraints: { exclusive_tags: [], exclusive_pairs: [], description: 'rules' } }
  await state.getEnum()
  assert.equal(requests, 1)
  await state.getEnum()
  assert.equal(requests, 1, 'complete cached enums do not refetch')
  state.api_case_configuration_filter = []
  assert.equal(state.hasEnumData(), false)
  await state.getEnum()
  assert.equal(requests, 2)
  assert.deepEqual(state.api_case_configuration_filter, [{ value: 'has_sql', label: '有 SQL' }])
})
