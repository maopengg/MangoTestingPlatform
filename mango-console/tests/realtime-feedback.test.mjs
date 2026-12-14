import assert from 'node:assert/strict'
import test from 'node:test'
import path from 'node:path'
import { readFileSync } from 'node:fs'
import ts from 'typescript'
import { createPinia, setActivePinia } from 'pinia'

function loader(overrides = {}) {
  const cache = new Map()
  return function load(filename) {
    const full = path.resolve(filename)
    if (cache.has(full)) return cache.get(full)
    const exports = {}; cache.set(full, exports)
    const source = ts.transpileModule(readFileSync(full, 'utf8'), { compilerOptions: {
      module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022,
    }}).outputText
    new Function('exports', 'require', source)(exports, id => {
      if (id in overrides) return overrides[id]
      if (id === 'pinia') return pinia
      if (id.startsWith('@/')) return load(path.resolve('src', id.slice(2)) + '.ts')
      if (id.startsWith('.')) return load(path.resolve(path.dirname(full), id) + '.ts')
      throw Error('Unexpected dependency ' + id)
    })
    return exports
  }
}
import * as pinia from 'pinia'
const fixture = (values = {}) => ({ schema_version: 1, event_id: 'event-1', recipient_id: '7', kind: 'task.result',
  level: 'success', resource_key: 'task:18', revision: 100, title: '示例任务', summary: '执行完成，结果已保存', status: 'success',
  task_id: '18', task_type: 'ui_case', business_id: '4', business_type: 'u_case', duration_seconds: 8, ...values })

test('snapshot refresh replaces an unchanged task placeholder name without replacing newer socket events', () => {
  const { reconcileFeedbackSnapshot } = loader()('src/utils/notifications/snapshot.ts')
  const old = fixture({ kind: 'task.progress', title: '未命名任务' })
  const start = new Map([[old.resource_key, old.event_id]])
  const named = { ...old, title: '真实业务名称', task_name: '批次任务', task_type_label: 'UI用例' }
  for (const truncated of [false, true]) {
    assert.equal(reconcileFeedbackSnapshot([old], start, [named], truncated)[0].title, '真实业务名称')
    assert.equal(reconcileFeedbackSnapshot([old], start, [named], truncated)[0].task_name, '批次任务')
    const newer = { ...old, event_id: 'new-event', title: '更新后的任务', revision: 200 }
    assert.equal(reconcileFeedbackSnapshot([newer], start, [named], truncated)[0].title, '更新后的任务')
  }
})

test('task name metadata is optional and rejects malformed values', () => {
  const { parseFeedback } = loader()('src/utils/notifications/protocol.ts')
  const progress = fixture({ kind: 'task.progress' })
  assert.equal(parseFeedback(progress).task_name, undefined)
  assert.equal(parseFeedback({ ...progress, task_name: '批次任务', task_type_label: 'UI用例' }).task_name, '批次任务')
  assert.equal(parseFeedback({ ...progress, task_name: {}, task_type_label: 'UI用例' }), null)
})

test('background task window restores its position only for its owner and stays closed after unpinning', t => {
  const storage = new Map()
  const previousStorage = Object.getOwnPropertyDescriptor(globalThis, 'sessionStorage')
  Object.defineProperty(globalThis, 'sessionStorage', {
    configurable: true,
    value: { getItem: key => storage.get(key) ?? null, setItem: (key, value) => storage.set(key, value) },
  })
  t.after(() => {
    if (previousStorage) Object.defineProperty(globalThis, 'sessionStorage', previousStorage)
    else delete globalThis.sessionStorage
  })
  const { useBackgroundTaskPanel } = loader()('src/store/modules/background-task-panel.ts')
  const restore = owner => {
    const panel = useBackgroundTaskPanel(createPinia())
    panel.setOwner(owner)
    return panel
  }
  const original = restore('7:1')
  original.setPinned(true)
  original.rememberPosition({ x: 200, y: 100 })
  assert.equal(restore('7:2').isPinned, false)
  const refreshed = restore('7:1')
  assert.equal(refreshed.isPinned, true)
  assert.deepEqual(refreshed.position, { x: 200, y: 100 })
  refreshed.setPinned(false)
  assert.equal(restore('7:1').isPinned, false)
  assert.deepEqual(restore('7:1').position, { x: 200, y: 100 })
})

test('unsubscribed notification still closes active task and emits business event without toast or unread', () => {
  setActivePinia(createPinia())
  const load = loader(), state = load('src/store/modules/realtime-feedback.ts').useRealtimeFeedback()
  const { createFeedbackProcessor } = load('src/utils/notifications/processor.ts')
  const calls = []
  const processor = createFeedbackProcessor({ event: event => { state.receive(event); calls.push('event') },
    message: () => calls.push('message'), toast: () => calls.push('toast') })
  processor.reset('current', '7')
  state.receive(fixture({ kind: 'task.progress' }))
  assert.equal(state.tasks.length, 1)
  assert.equal(processor.receive({ feedback: fixture({ subscription_key: 'task_result', notification_enabled: false }) }, 'current'), true)
  assert.deepEqual(calls, ['event'])
  assert.equal(state.tasks.length, 0)
  assert.equal(state.recent, null)
  assert.equal(processor.receive({ feedback: fixture({ event_id: 'next', revision: 101 }) }, 'current'), true)
  assert.deepEqual(calls, ['event', 'event', 'message', 'toast'])
  const { parseFeedback } = load('src/utils/notifications/protocol.ts')
  assert.equal(parseFeedback(fixture({ notification_enabled: 'false' })), null)
})

test('three-end notification enum matches shared schema and explicit level wins over code', () => {
  const load = loader(), { NotificationLevelEnum } = load('src/types/notification-level.generated.ts')
  const snapshot = JSON.parse(readFileSync('../MangoServer/src/apps/system/tests/snapshots/shared_contracts.json', 'utf8'))
  assert.deepEqual(Object.values(NotificationLevelEnum), snapshot.SocketEnvelopeContract.$defs.NotificationLevelEnum.enum)
  const { decodeFeedback } = load('src/utils/notifications/protocol.ts')
  assert.deepEqual(Object.keys(load('src/utils/notifications/levels.ts').feedbackLevelPresentation), Object.values(NotificationLevelEnum))
  for (const level of Object.values(NotificationLevelEnum)) for (const code of [200, 300]) {
    assert.equal(decodeFeedback({ code, level, msg: '示例' }, '7').level, level)
  }
  assert.equal(decodeFeedback({ code: 200, level: 'unknown', msg: '示例' }, '7'), null)
  assert.equal(decodeFeedback({ code: 200, level: 'success', data: { func_name: 'u_test_case' } }, '7').level, 'info')
})

test('message center counts use explicit enum level even when business code differs', () => {
  setActivePinia(createPinia())
  const store = loader()('src/store/modules/notification-message.ts').useNotificationMessage()
  for (const code of [200, 300]) for (const level of ['info', 'success', 'warning', 'error']) {
    store.addMessage('示例', '示例', code, { level })
    assert.equal(store.messageContentList[0].status, level === 'success' ? 1 : level === 'error' ? 0 : 2)
  }
})

test('shared level presentation covers four Notification types and keeps idle neutral', () => {
  const { feedbackLevelPresentation, feedbackHeadline, messageLevel, feedbackStatusText } = loader()('src/utils/notifications/levels.ts')
  assert.deepEqual(Object.keys(feedbackLevelPresentation), ['info', 'success', 'warning', 'error'])
  assert.equal(feedbackLevelPresentation.warning.duration, 8000)
  assert.equal(feedbackLevelPresentation.error.duration, 8000)
  assert.equal(feedbackLevelPresentation.info.duration, 4000)
  assert.equal(feedbackLevelPresentation.success.duration, 4000)
  assert.equal(messageLevel({ level: 'warning', status: 2 }), 'warning')
  assert.equal(messageLevel({ status: 1 }), 'success')
  assert.equal(messageLevel({ status: 0 }), 'error')
  assert.equal(feedbackStatusText('cancelled'), '已取消')
  const idle = { recent: null, tasks: [], connection: 'connected', snapshotFailed: false, hasMore: false }
  assert.equal(feedbackHeadline(idle).level, 'neutral')
  const component = readFileSync('src/components/feedback/RealtimeFeedbackStatus.vue', 'utf8')
  assert.match(component, /<a-popover\s+v-if="tasks.length \|\| state.recent"/)
  assert.equal(feedbackHeadline({ ...idle, tasks: [fixture({ status: 'running' })] }).level, 'info')
  assert.equal(feedbackHeadline({ ...idle, snapshotFailed: true }).level, 'neutral')
  assert.equal(feedbackHeadline({ ...idle, connection: 'reconnecting' }).level, 'neutral')
  for (const level of ['info', 'success', 'warning', 'error']) {
    assert.equal(feedbackHeadline({ ...idle, recent: fixture({ level }) }).level, level)
  }
  const headline = feedbackHeadline({ ...idle, tasks: [fixture({ status: 'running' })], recent: fixture({ level: 'error' }) })
  assert.equal(headline.level, 'info'); assert.match(headline.label, /正在执行/)
})

test('background task details describe cleanup and Case execution actions', () => {
  const { backgroundTaskTitle, feedbackHeadline } = loader()('src/utils/notifications/levels.ts')
  const cleanup = fixture({ task_type: 'data_factory_cleanup', title: '示例模板', status: 'running' })
  assert.equal(backgroundTaskTitle(cleanup, true), '正在清理模板「示例模板」生成的数据')
  assert.equal(backgroundTaskTitle({ ...cleanup, status: 'pending' }, true), '等待清理模板「示例模板」生成的数据')
  assert.equal(backgroundTaskTitle({ ...cleanup, title: '数据工厂清理' }, true), '正在清理数据工厂生成的数据')
  const testCase = fixture({ title: '示例 Case', status: 'running' })
  assert.equal(backgroundTaskTitle(testCase, true), '正在执行用例「示例 Case」')
  assert.equal(backgroundTaskTitle({ ...testCase, status: 'pending', task_type: 'pytest_execution' }, true),
    '等待执行用例「示例 Case」')
  assert.equal(backgroundTaskTitle({ ...testCase, task_type: 'api_execution', business_type: 'a_api_case' }, true),
    '正在执行用例「示例 Case」')
  assert.equal(backgroundTaskTitle({ ...testCase, title: 'UI用例', task_type_label: 'UI用例' }, true), '正在执行用例')
  assert.equal(backgroundTaskTitle({ ...testCase, task_type: 'api_execution', business_type: 'a_api_info' }, true),
    '示例 Case')
  assert.equal(backgroundTaskTitle(testCase), '示例 Case')
  assert.match(feedbackHeadline({ tasks: [cleanup], recent: null }).label, /清理模板「示例模板」生成的数据/)
})

test('task headline summarizes two names, separates queue count and omits completed tasks', () => {
  const { feedbackHeadline, activeFeedbackTasks } = loader()('src/utils/notifications/levels.ts')
  const tasks = [fixture({ title: '已完成名称', status: 'success' }), ...Array.from({ length: 13 }, (_, i) =>
    fixture({ title: `业务任务${i + 1}`, status: i < 3 ? 'running' : 'pending' }))]
  const state = { tasks, recent: fixture({ level: 'error', title: '临时错误' }), connection: 'connected', snapshotFailed: false, hasMore: false }
  const headline = feedbackHeadline(state)
  assert.equal(headline.label, '正在执行：业务任务1、业务任务2等 3 项 · 排队 10 项')
  assert.doesNotMatch(headline.label, /业务任务3|已完成名称|临时错误/)
  assert.equal(activeFeedbackTasks(tasks).length, 13)
  assert.equal(feedbackHeadline({ ...state, tasks: tasks.map(task => ({ ...task, status: 'claimed' })), recent: null }).names.startsWith('等待执行：'), true)
  assert.match(feedbackHeadline({ ...state, hasMore: true }).label, /还有更多/)
})

test('transient feedback replaces timers safely, expires and disposes without stale callbacks', t => {
  const callbacks = [], shown = []
  t.mock.method(globalThis, 'setTimeout', (callback, duration) => { callbacks.push({ callback, duration }); return callbacks.length })
  t.mock.method(globalThis, 'clearTimeout', () => {})
  const { createTransientFeedback } = loader()('src/utils/notifications/transient.ts')
  const temporary = createTransientFeedback(value => shown.push(value))
  temporary.show('成功', 4000)
  temporary.show('告警', 8000)
  assert.deepEqual(callbacks.map(item => item.duration), [4000, 8000])
  callbacks[0].callback(); assert.equal(shown.at(-1), '告警')
  callbacks[1].callback(); assert.equal(shown.at(-1), null)
  temporary.show('新账号提示', 4000); temporary.clear()
  callbacks[2].callback(); assert.equal(shown.at(-1), null)
  temporary.dispose(); const before = shown.length
  temporary.show('不再接收', 4000); assert.equal(shown.length, before)
})

test('runtime times ordinary feedback and stores failures without a temporary title bar timer', t => {
  setActivePinia(createPinia())
  const callbacks = [], user = { userId: 7, roleId: 1, token: 'fixture' }
  t.mock.method(globalThis, 'setTimeout', (callback, duration) => { callbacks.push({ callback, duration }); return callbacks.length })
  t.mock.method(globalThis, 'clearTimeout', () => {})
  const previous = globalThis.window; globalThis.window = new EventTarget()
  t.after(() => { globalThis.window = previous })
  const load = loader({ '@/store/modules/user': { default: () => user },
    './presenter': { clearFeedbackNotifications() {}, showFeedbackNotification() {} } })
  const { receiveFeedback, feedbackContext } = load('src/utils/notifications/runtime.ts')
  const state = load('src/store/modules/realtime-feedback.ts').useRealtimeFeedback()
  const messages = load('src/store/modules/notification-message.ts').useNotificationMessage()
  receiveFeedback({ feedback: fixture({ kind: 'notice', event_id: 'notice-1' }) }, feedbackContext())
  assert.equal(callbacks.at(-1).duration, 4000)
  callbacks.at(-1).callback(); assert.equal(state.recent, null)
  receiveFeedback({ feedback: fixture({ kind: 'task.progress', status: 'running', event_id: 'progress-1', revision: 101 }) }, feedbackContext())
  receiveFeedback({ feedback: fixture({ kind: 'notice', resource_key: 'notice:2', event_id: 'notice-2', level: 'error' }) }, feedbackContext())
  assert.equal(state.recent, null)
  receiveFeedback({ feedback: fixture({ event_id: 'result-1', revision: 102, status: 'failed', level: 'error' }) }, feedbackContext())
  assert.equal(state.tasks.length, 0)
  assert.equal(state.recent, null)
  assert.equal(callbacks.length, 1)
  assert.equal(messages.latestUnreadFailure.eventId, 'result-1')
  receiveFeedback({ feedback: fixture({ kind: 'notice', resource_key: 'notice:3', event_id: 'notice-3', level: 'warning' }) }, feedbackContext())
  assert.equal(callbacks.at(-1).duration, 8000)
  user.token = 'another-session'
  load('src/utils/notifications/runtime.ts').synchronizeFeedbackIdentity()
  callbacks.at(-1).callback(); assert.equal(state.recent, null)
})

test('legacy negative result remains warning and cannot claim a confirmed failure', () => {
  const { decodeFeedback } = loader()('src/utils/notifications/protocol.ts')
  const result = decodeFeedback({ code: 300, data: { func_name: 'u_test_case' } }, '7')
  assert.equal(result.level, 'warning'); assert.equal(result.kind, 'legacy.result')
})

test('all actuator Web events have explicit quiet/result behavior and final steps are not progress', () => {
  const load = loader(), { decodeFeedback } = load('src/utils/notifications/protocol.ts')
  const quiet = ['u_page_steps', 'u_page_step_node_progress', 'u_live_workspace_status',
    't_set_operation_options', 't_set_actuator_config_snapshot', 't_set_actuator_config_save_result']
  const results = ['u_test_case', 'u_test_suite_details', 'p_test_case', 'p_test_suite_details']
  for (const name of quiet) assert.equal(decodeFeedback({ code: 200, data: { func_name: name } }, '7').kind, 'operation.progress')
  for (const name of results) for (const code of [200, 300]) {
    const event = decodeFeedback({ code, data: { func_name: name } }, '7')
    assert.equal(event.kind, 'legacy.result'); assert.notEqual(event.level, 'success')
  }
  for (const code of [200, 300]) {
    const event = decodeFeedback({ code, data: { func_name: 'u_page_steps', func_args: { is_final: true } } }, '7')
    assert.equal(event.kind, 'legacy.result'); assert.equal(event.level, code === 200 ? 'info' : 'warning')
  }
  for (const name of ['t_set_actuator_config_snapshot', 't_set_actuator_config_save_result']) {
    const event = decodeFeedback({ code: 200, data: { func_name: name, func_args: { status: false } } }, '7')
    assert.equal(event.level, 'error'); assert.equal(event.status, 'failed'); assert.doesNotMatch(event.title, /已更新/)
    const notifications = []
    const p = load('src/utils/notifications/processor.ts').createFeedbackProcessor({ event: () => {},
      message: () => notifications.push('message'), toast: () => notifications.push('toast') })
    p.reset('session', '7'); p.receive({ feedback: event }, 'session')
    assert.deepEqual(notifications, [])
  }
})

test('server feedback contract is checked and projected to metadata only', () => {
  const { parseFeedback } = loader()('src/utils/notifications/protocol.ts')
  assert.equal(parseFeedback(fixture()).kind, 'task.result')
  for (const patch of [{ schema_version: 2 }, { revision: -1 }, { recipient_id: 'unknown' },
    { kind: 'unknown' }, { task_id: 9007199254740993 }, { summary: 'x'.repeat(501) }, { duration_seconds: -1 }]) {
    assert.equal(parseFeedback(fixture(patch)), null)
  }
  assert.equal('result' in parseFeedback({ ...fixture(), result: { password: 'example' } }), false)
})

test('old result and heartbeat messages cannot masquerade as confirmed success', () => {
  const { decodeFeedback } = loader()('src/utils/notifications/protocol.ts')
  for (const name of ['u_test_case', 'p_test_case', 'u_test_suite_details', 'p_test_suite_details', 'executor_task_result']) {
    const event = decodeFeedback({ code: 200, msg: '测试通过', data: { func_name: name } }, '7')
    assert.equal(event.kind, 'legacy.result'); assert.equal(event.level, 'info')
    assert.doesNotMatch(event.summary, /测试通过/)
  }
  assert.equal(decodeFeedback({ code: 200, connection_id: 'example', msg: 'connected' }, '7'), null)
  assert.equal(decodeFeedback({ feedback: { schema_version: 3 }, msg: 'test' }, '7'), null)
  for (const value of [null, [], 3, 'invalid']) assert.equal(decodeFeedback(value, '7'), null)
})

test('cross-tab toast claims are scoped, bounded, expiring and contain only digests', () => {
  const { claimFeedbackToast } = loader()('src/utils/notifications/toast-coordination.ts')
  const saved = new Map(), storage = { getItem: key => saved.get(key) || null, setItem: (key, value) => saved.set(key, value) }
  const digest = 'a'.repeat(64)
  assert.equal(claimFeedbackToast(storage, '7:2', digest, 10), true)
  assert.equal(claimFeedbackToast(storage, '7:2', digest, 20), false)
  assert.equal(claimFeedbackToast(storage, '7:3', digest, 20), true)
  assert.equal(claimFeedbackToast(storage, '7:2', digest, 30 * 60_000 + 11), true)
  for (let n = 0; n < 250; n++) claimFeedbackToast(storage, '8:2', n.toString(16).padStart(64, '0'), 100)
  assert.equal(JSON.parse(saved.get('mango:feedback-toast:8:2')).length, 200)
  assert.equal(claimFeedbackToast({ getItem: () => { throw Error('blocked') } }, '7:2', digest), true)
})

test('snapshot cleanup preserves tasks added or updated by Socket while request was in flight', () => {
  const { reconcileFeedbackSnapshot } = loader()('src/utils/notifications/snapshot.ts')
  const stale = fixture({ event_id: 'old', resource_key: 'task:1' })
  const changed = fixture({ event_id: 'newer', resource_key: 'task:2' })
  const added = fixture({ event_id: 'added', resource_key: 'task:3' })
  const started = new Map([['task:1', 'old'], ['task:2', 'old-2']])
  assert.deepEqual(reconcileFeedbackSnapshot([stale, changed, added], started, [], false), [changed, added])
  assert.equal(reconcileFeedbackSnapshot([stale], started, [], true).length, 1)
  assert.equal(reconcileFeedbackSnapshot([stale], started, [stale], false).length, 1)
})

test('progress/config messages are silent and text with credentials is not exposed', () => {
  const { decodeFeedback } = loader()('src/utils/notifications/protocol.ts')
  for (const name of ['u_page_steps', 'u_page_step_node_progress', 'u_live_workspace_status', 't_set_userinfo']) {
    assert.equal(decodeFeedback({ data: { func_name: name } }, '7').kind, 'operation.progress')
  }
  assert.doesNotMatch(decodeFeedback({ msg: 'password=example-secret' }, '7').summary, /example-secret/)
})

test('deduplication happens before message/toast, stale progress cannot overwrite final result', () => {
  const load = loader(), events = [], messages = [], toasts = []
  const p = load('src/utils/notifications/processor.ts').createFeedbackProcessor({
    event: e => events.push(e), message: e => messages.push(e), toast: e => toasts.push(e),
  })
  p.reset('session-1', '7')
  assert.equal(p.receive({ feedback: fixture() }, 'session-1'), true)
  assert.equal(p.receive({ feedback: fixture() }, 'session-1'), false)
  assert.equal(p.receive({ feedback: fixture({ event_id: 'old', kind: 'task.progress', revision: 99 }) }, 'session-1'), false)
  assert.equal(p.receive({ feedback: fixture({ event_id: 'snapshot', kind: 'task.progress', revision: 101 }) }, 'session-1'), false)
  assert.equal(events.length, 1); assert.equal(messages.length, 1); assert.equal(toasts.length, 1)
})

test('wrong recipient, old login context and role switch cannot leak messages', () => {
  let count = 0
  const p = loader()('src/utils/notifications/processor.ts').createFeedbackProcessor({
    event: () => count++, message() {}, toast() {},
  })
  p.reset('session-1', '7')
  assert.equal(p.receive({ feedback: fixture({ recipient_id: '8' }) }, 'session-1'), false)
  p.reset('session-2', '8')
  assert.equal(p.receive({ feedback: fixture() }, 'session-1'), false)
  assert.equal(p.receive({ feedback: fixture() }, 'session-2'), false)
  assert.equal(count, 0)
})

test('progress and device state update state but never create unread messages or toasts', () => {
  let events = 0, notifications = 0
  const p = loader()('src/utils/notifications/processor.ts').createFeedbackProcessor({
    event: () => events++, message: () => notifications++, toast: () => notifications++,
  })
  p.reset('session', '7')
  for (const [index, kind] of ['task.progress', 'operation.progress', 'executor.state'].entries()) {
    p.receive({ feedback: fixture({ event_id: String(index), resource_key: String(index), kind }) }, 'session')
  }
  assert.equal(events, 3); assert.equal(notifications, 0)
})

test('message store prevents duplicate unread increments and preserves explicit read state', () => {
  setActivePinia(createPinia())
  const messages = loader()('src/store/modules/notification-message.ts').useNotificationMessage()
  messages.addMessage('time', '示例反馈', 200, { eventId: 'event-1', read: false })
  messages.addMessage('time', '示例反馈', 200, { eventId: 'event-1', read: false })
  assert.equal(messages.messageUnreadCount, 1)
  assert.equal(messages.messageContentList.length, 1)
  messages.markAllMessagesRead()
  assert.equal(messages.messageUnreadCount, 0)
})

test('only unread failures are held in the title bar and acknowledgements retain message history', () => {
  setActivePinia(createPinia())
  const messages = loader()('src/store/modules/notification-message.ts').useNotificationMessage()
  messages.addMessage('示例', '第一次失败', 300, { eventId: 'failure-1', level: 'error' })
  messages.addMessage('示例', '第二次失败', 300, { eventId: 'failure-2', level: 'error' })
  messages.addMessage('示例', '执行成功', 200, { eventId: 'success', level: 'success', read: false })
  messages.addMessage('示例', '执行告警', 300, { eventId: 'warning', level: 'warning', read: false })
  assert.equal(messages.latestUnreadFailure.eventId, 'failure-2')

  messages.markMessageRead('failure-2')
  messages.markMessageRead('failure-2')
  assert.equal(messages.latestUnreadFailure.eventId, 'failure-1')
  assert.equal(messages.messageUnreadCount, 3)
  assert.equal(messages.messageContentList.length, 4)
  messages.markAllMessagesRead()
  assert.equal(messages.latestUnreadFailure, undefined)
})

test('the inbox keeps confirmed results and actionable recording outcomes, with one report per batch', () => {
  const businessEvents = [], inboxEvents = [], toastEvents = []
  const { createFeedbackProcessor } = loader()('src/utils/notifications/processor.ts')
  const processor = createFeedbackProcessor({
    event: (event, keepInInbox) => businessEvents.push([event.event_id, keepInInbox]),
    message: event => inboxEvents.push(event.event_id),
    toast: event => toastEvents.push(event.event_id),
  })
  processor.reset('current', '7')
  const entries = [
    ['queued', { kind: 'task.progress', status: 'pending', level: 'info' }],
    ['task-final', { kind: 'task.result', status: 'failed', level: 'error' }],
    ['batch-detail-1', { kind: 'legacy.result', level: 'info', subscription_key: 'executor_default' }],
    ['batch-detail-2', { kind: 'legacy.result', level: 'warning', subscription_key: 'executor_default' }],
    ['batch-report', { kind: 'notice', level: 'error', subscription_key: 'report_result' }],
    ['recorded', { kind: 'notice', level: 'success', subscription_key: 'api_recording' }],
    ['recording-skipped', { kind: 'notice', level: 'info', subscription_key: 'api_recording' }],
    ['recording-warning', { kind: 'notice', level: 'warning', subscription_key: 'api_recording' }],
    ['operation-error', { kind: 'notice', level: 'error', subscription_key: 'executor_default' }],
    ['connection', { kind: 'executor.state', level: 'warning', subscription_key: 'required' }],
    ['risk-notice', { kind: 'notice', level: 'warning', subscription_key: 'required' }],
    ['muted-report', { kind: 'notice', level: 'error', subscription_key: 'report_result', notification_enabled: false }],
  ]
  for (const [id, fields] of entries) {
    const feedback = fixture({ ...fields, event_id: id, resource_key: id })
    assert.equal(processor.receive({ feedback }, 'current'), true)
  }
  assert.deepEqual(inboxEvents, ['task-final', 'batch-report', 'recorded', 'recording-warning'])
  assert.deepEqual(toastEvents, [
    'task-final', 'batch-report', 'recorded', 'recording-skipped', 'recording-warning', 'operation-error', 'risk-notice',
  ])
  assert.deepEqual(businessEvents.map(([id]) => id), entries.map(([id]) => id))
  assert.deepEqual(businessEvents.filter(([, keep]) => keep).map(([id]) => id), inboxEvents)
})

test('task state is bounded and confirmed result removes only its own active task', () => {
  setActivePinia(createPinia())
  const state = loader()('src/store/modules/realtime-feedback.ts').useRealtimeFeedback()
  for (let index = 0; index < 101; index++) state.receive(fixture({ kind: 'task.progress', resource_key: `task:${index}` }))
  assert.equal(state.tasks.length, 100)
  state.receive(fixture({ kind: 'task.result', resource_key: 'task:100' }))
  assert.equal(state.tasks.length, 99)
  assert.equal(state.recent.kind, 'task.result')
})
