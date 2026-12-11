import assert from 'node:assert/strict'
import test from 'node:test'
import path from 'node:path'
import { readFileSync } from 'node:fs'
import * as jsonc from 'jsonc-parser'
import { parse, compileScript, compileTemplate, compileStyle } from '@vue/compiler-sfc'
import { loadModule } from './helpers/auth-config-harness.mjs'
import { harness, flush } from './helpers/case-details-harness.mjs'

const lossless = loadModule('src/utils/serialization/lossless-json.ts', { 'jsonc-parser': jsonc })
const operations = loadModule('src/components/forms/datasource-operation.ts', { '@/utils/serialization/lossless-json': lossless })
const filename = path.resolve('src/components/forms/DatasourceOperationEditor.vue')
function editor(props) {
  return harness('DatasourceOperationEditor', 'kind,draft,rawMode,error,changed,commit,switchMode', {
    filename, props: { modelValue: '', ...props }, modules: { '@/utils/serialization/lossless-json': lossless },
  })
}

test('SQL、ES、Redis及未加载类型按真实类型动态分派', async t => {
  const h = editor({ dbType: 0 }); t.after(h.close)
  assert.equal(h.kind.value, 'sql')
  h.props.dbType = 20; await flush(); assert.equal(h.kind.value, 'es')
  h.props.dbType = 10; await flush(); assert.equal(h.kind.value, 'redis')
  h.props.dbType = undefined; await flush(); assert.equal(h.kind.value, 'unknown')
})

test('任意ES业务体、大整数、数组、查询参数及无body精确保留', () => {
  const draft = operations.operationDraft('{"method":"DELETE","path":"/example/_doc/1","params":{"if_seq_no":2128446443109740607},"body":null}', 'es')
  let text = operations.serializeOperation(draft, 'es')
  assert.match(text, /2128446443109740607/)
  assert.equal(JSON.parse(text).body, null)
  draft.body = '[{"arbitrary":{"nested":[true,null,"A B"]}}]'
  text = operations.serializeOperation(draft, 'es')
  assert.deepEqual(JSON.parse(text).body, [{ arbitrary: { nested: [true, null, 'A B'] } }])
})

test('旧ES index/query可回显，切换结构化后生成等价请求而不是清空', () => {
  const value = operations.operationDraft('{"index":"example","query":{"match_all":{}}}', 'es')
  assert.equal(value.path, '/example/_search')
  assert.deepEqual(JSON.parse(operations.serializeOperation(value, 'es')).body, { match_all: {} })
})

test('SQL原文默认不包装，有参数时按绑定参数结构保存', () => {
  const draft = operations.operationDraft('SELECT :id', 'sql')
  assert.equal(operations.serializeOperation(draft, 'sql'), 'SELECT :id')
  draft.parameters = '{"id":"${{id}}"}'
  assert.deepEqual(JSON.parse(operations.serializeOperation(draft, 'sql')), { sql: 'SELECT :id', parameters: { id: '${{id}}' } })
})

test('Redis Args保持空格、数字与JSON字符串，不按空格重组', () => {
  const draft = operations.operationDraft('{"command":"HSET","args":["example key","field","{\\"name\\":\\"A B\\"}",1]}', 'redis')
  assert.deepEqual(JSON.parse(operations.serializeOperation(draft, 'redis')).args, ['example key', 'field', '{"name":"A B"}', 1])
})

test('旧Redis命令保留原文，不猜测拆参', t => {
  const text = 'SET "example key" "A B"'
  const h = editor({ dbType: 10, modelValue: text }); t.after(h.close)
  assert.equal(h.rawMode.value, true)
  assert.equal(h.draft.value.raw, text)
  assert.equal(h.commit(), true)
  assert.equal(h.events.find(x => x[0] === 'update:modelValue')[1], text)
})

test('旧ES配置直接保存不隐式迁移请求与结果提取语义', t => {
  const text = '{"index":"example","query":{"query":{"match_all":{}}}}'
  const h = editor({ dbType: 20, modelValue: text }); t.after(h.close)
  assert.equal(h.rawMode.value, true)
  assert.equal(h.commit(), true)
  assert.equal(h.events.find(x => x[0] === 'update:modelValue')[1], text)
})

test('非法JSON只保留本地草稿，不提交，不清空原配置', t => {
  const original = '{"method":"POST","path":"/example/_search","body":{"match_all":{}}}'
  const h = editor({ dbType: 20, modelValue: original }); t.after(h.close)
  h.draft.value.body = '{'; h.changed()
  assert.equal(h.commit(), false)
  assert.equal(h.events.filter(x => x[0] === 'update:modelValue').length, 0)
  assert.equal(h.props.modelValue, original)
  assert.equal(h.events.filter(x => x[0] === 'draft-change').at(-1)[1], true)
  h.draft.value.body = '{}'; assert.equal(h.commit(), true)
})

test('重新选择数据源时可恢复未完成的结构化草稿', t => {
  const h = editor({ dbType: 20, initialSnapshot: { draft: { ...operations.operationDraft('', 'es'), path: '/example', body: '{' }, rawMode: false, pending: true } })
  t.after(h.close)
  assert.equal(h.draft.value.body, '{')
  assert.equal(h.commit(), false)
  assert.equal(h.events[0][1], true)
})

test('NDJSON逐行校验，不强制转换成JSON对象', () => {
  const draft = operations.operationDraft('', 'es')
  draft.path = '/_bulk'; draft.bodyFormat = 'ndjson'; draft.body = '{"delete":{"_id":"1"}}\n'
  assert.equal(JSON.parse(operations.serializeOperation(draft, 'es')).body, draft.body)
  draft.body = '{bad'; assert.throws(() => operations.serializeOperation(draft, 'es'))
})

test('公共编辑器及列表SFC可编译', () => {
  for (const name of ['DatasourceOperationEditor', 'DataSourceOperationList']) {
    const file = `src/components/forms/${name}.vue`, descriptor = parse(readFileSync(file, 'utf8')).descriptor
    const script = compileScript(descriptor, { id: name })
    assert.deepEqual(compileTemplate({ source: descriptor.template.content, filename: file, id: name, compilerOptions: { bindingMetadata: script.bindings } }).errors, [])
    for (const style of descriptor.styles) assert.deepEqual(compileStyle({ source: style.content, filename: file, id: name }).errors, [])
  }
})

test('父表单校验提交最新配置但不触发blur递归保存', t => {
  const h = editor({ dbType: 20, modelValue: '{"method":"GET","path":"/example"}' }); t.after(h.close)
  h.draft.value.path = '/example/_doc/1'
  assert.equal(h.exposed.validate(), true)
  assert.equal(h.events.some(x => x[0] === 'blur'), false)
  assert.match(h.events.find(x => x[0] === 'update:modelValue')[1], /_doc\/1/)
})

test('列表保存最新JSON对象，切换数据源保留每个数据源草稿', t => {
  const item = { datasource_alias: 1, value: { method: 'GET', path: '/example' } }
  const h = harness('DataSourceOperationList', 'validate,onOperationInput,onDatasourceChange,selectedDatasourceType,setEditor,saveEditorSnapshot', {
    filename: path.resolve('src/components/forms/DataSourceOperationList.vue'),
    props: { dataList: [item], datasourceOptions: [{ value: 1, dbType: 20 }, { value: 2, dbType: 10 }] },
    modules: { '@/utils/serialization/lossless-json': lossless,
      '@/hooks/uitest/use-live-workbench-scope': { useLiveWorkbenchScope: () => ({ capture: () => ({}), isCurrent: () => true }) } },
  }); t.after(h.close)
  const row = h.props.dataList[0]
  h.selectedDatasourceType(row)
  h.setEditor(row, { validate: () => { h.onOperationInput(row, '{"method":"GET","path":"/example/_doc/1"}'); return true } })
  assert.equal(h.validate(), true)
  assert.equal(row.value.path, '/example/_doc/1')
  row.datasource_alias = 2; h.onDatasourceChange(row, 0)
  assert.equal(row.value, '')
  h.onOperationInput(row, '{"command":"GET","args":["example key"]}')
  row.datasource_alias = 1; h.onDatasourceChange(row, 0)
  assert.equal(row.value.path, '/example/_doc/1')
  row.datasource_alias = 2; h.onDatasourceChange(row, 0)
  assert.deepEqual(row.value.args, ['example key'])
})
