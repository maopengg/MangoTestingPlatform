import assert from 'node:assert/strict'
import test from 'node:test'
import { readFileSync } from 'node:fs'
import { compileScript, parse } from '@vue/compiler-sfc'
import { createSSRApp, h, reactive } from 'vue'
import * as vue from 'vue'
import { renderToString } from '@vue/server-renderer'
import ts from 'typescript'

test('empty task status stays hidden even when synchronization fails; actual tasks and recent feedback remain visible', async () => {
  const { descriptor } = parse(readFileSync('src/components/feedback/RealtimeFeedbackStatus.vue', 'utf8'))
  const script = compileScript(descriptor, { id: 'status-test', inlineTemplate: true }).content
  const source = ts.transpileModule(script, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText
  const state = reactive({ connection: 'connected', recent: null, tasks: [], hasMore: false, snapshotFailed: false, snapshotLoading: false })
  const exports = {}
  new Function('exports', 'require', source)(exports, id => {
    if (id === 'vue') return vue
    if (id === '@/hooks/feedback/useRealtimeFeedback') return { useRealtimeFeedback: () => ({ state, refresh() {} }) }
    if (id === '@/utils/notifications/levels') {
      const result = {}
      new Function('exports', ts.transpileModule(readFileSync('src/utils/notifications/levels.ts', 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText)(result)
      return result
    }
    if (id.endsWith('MangoPanelSpin.vue')) return { default: { setup(_, { slots }) { return () => h('div', slots.default?.()) } } }
    if (id.endsWith('.vue')) return { default: {} }
    if (id.includes('/es/icon')) return Object.fromEntries(['IconSync', 'IconInfoCircle', 'IconCheckCircle', 'IconExclamationCircle', 'IconCloseCircle'].map(name => [name, { render: () => h('i') }]))
    throw Error(id)
  })
  async function render() {
    const app = createSSRApp(exports.default)
    app.component('a-popover', { setup(_, { slots }) { return () => h('div', [slots.default?.(), slots.content?.()]) } })
    app.component('a-button', { setup(_, { slots }) { return () => h('button', slots.default?.()) } })
    return renderToString(app)
  }
  const idle = await render()
  assert.doesNotMatch(idle, /<button|mango-realtime-status__trigger|暂无活动任务/)
  state.tasks = [{ status: 'running', title: '示例业务用例', task_id: '12345', resource_key: 'task:12345' }]
  const running = await render()
  assert.match(running, /<button[^>]*.*正在执行：示例业务用例/s)
  assert.match(running, /示例业务用例/)
  assert.doesNotMatch(running, /12345|同步状态|重试|每 5 秒补查|实时连接正常|仅展示最近/)
  assert.equal((running.match(/<button/g) || []).length, 1)
  state.tasks = []; state.connection = 'reconnecting'
  assert.doesNotMatch(await render(), /<button|mango-realtime-status__trigger|实时连接待恢复/)
  state.connection = 'connected'; state.snapshotFailed = true
  assert.doesNotMatch(await render(), /<button|mango-realtime-status__trigger|任务状态待同步/)
  state.tasks = [{ status: 'running', title: '执行中业务名称' }]
  assert.match(await render(), /正在执行：执行中业务名称/)
  assert.doesNotMatch(await render(), /任务状态待同步/)
  state.tasks = []; state.snapshotFailed = false
  state.recent = { title: '执行完成', level: 'success' }
  assert.match(await render(), /执行完成 · 成功/)
  state.recent = null
  assert.doesNotMatch(await render(), /<button|mango-realtime-status__trigger/)
})
