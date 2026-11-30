import test from 'node:test'
import assert from 'node:assert/strict'
import path from 'node:path'
import * as vue from 'vue'
import { harness, deferred, flush } from './helpers/case-details-harness.mjs'

const rows = () => [
  { key: 'task_result', group: '测试执行', name: '任务执行结果', description: '完成反馈', configurable: true, default_enabled: true, enabled: true },
  { key: 'report_result', group: '测试执行', name: '测试报告完成', description: '报告反馈', configurable: true, default_enabled: true, enabled: true },
  { key: 'executor_default', group: '始终接收', name: '执行器默认反馈', description: '默认反馈', configurable: false, default_enabled: true, enabled: true },
]
const success = data => ({ code: 200, data })
function setup(t, api = {}) {
  const user = vue.reactive({ userId: 7, roleId: 1, token: 'fixture-a', selected_environment: 0 })
  const route = vue.reactive({ path: '/personal/info' })
  const requests = [], hooks = [], notifications = []
  const h = harness('NotificationSubscriptionsPanel', 'items,loading,failed,savingKey,reload:load,toggle,restore', {
    base: path.resolve('src/views/personal'), modules: {
      vue: { ...vue, onMounted: fn => hooks.push(fn), onActivated() {} },
      'vue-router': { useRoute: () => route },
      '@/store/modules/user': { default: () => user },
      '@arco-design/web-vue': { Message: { success: text => notifications.push(text), error() {} } },
      '@/api/user/notification-subscriptions': { getNotificationSubscriptions: async token => {
        requests.push({ read: token }); return api.read ? api.read(token) : success({ items: rows() })
      } },
      '@/api/user/user': { updateUserConfig: async (data, context) => {
        requests.push({ data, context }); return api.save ? api.save(data, context) : success([])
      } },
    },
  })
  t.after(h.close)
  hooks.forEach(fn => fn())
  return { ...h, user, route, requests, notifications }
}

test('catalog is server-owned; fixed entries cannot be disabled and defaults stay enabled', async t => {
  const h = setup(t); await flush()
  assert.equal(h.items.value.length, 3)
  const helper = h.load('notification-subscriptions.ts')
  assert.throws(() => helper.subscriptionDisabledKeys(h.items.value, 'executor_default', false))
  assert.deepEqual(helper.subscriptionDisabledKeys(h.items.value, 'task_result', false), ['task_result'])
  assert.throws(() => helper.readNotificationSubscriptions(success({ items: [...rows(), rows()[0]] })))
  assert.throws(() => helper.readNotificationSubscriptions(success({ items: rows().map(item => ({ ...item, enabled: false })) })))
  await h.toggle(h.items.value[2]); assert.equal(h.requests.length, 1)
})

test('switch waits for server, blocks duplicate saves and failure preserves selection', async t => {
  const pending = deferred()
  const h = setup(t, { save: () => pending.promise }); await flush()
  const first = h.toggle(h.items.value[0]); await flush()
  assert.equal(h.items.value[0].enabled, true)
  assert.equal(h.savingKey.value, 'task_result')
  await h.toggle(h.items.value[1]); assert.equal(h.requests.length, 2)
  pending.reject(Error('fixture')); await first
  assert.equal(h.items.value[0].enabled, true)
  assert.equal(h.savingKey.value, '')
})

test('save only disabled keys, restore all and pin authentication to the originating account', async t => {
  const h = setup(t); await flush()
  await h.toggle(h.items.value[0])
  assert.equal(h.items.value[0].enabled, false)
  assert.deepEqual(h.requests[1], { data: [{ key: 'notification_subscriptions', value: { version: 1, disabled: ['task_result'] } }], context: { token: 'fixture-a' } })
  await h.restore()
  assert.equal(h.items.value.every(item => item.enabled), true)
  assert.deepEqual(h.requests[2].data[0].value.disabled, [])
})

test('late reads and saves cannot mutate another identity or hidden page', async t => {
  const oldRead = deferred(), oldSave = deferred()
  const h = setup(t, { read: token => token === 'fixture-a' ? oldRead.promise : success({ items: rows() }), save: () => oldSave.promise })
  h.user.token = 'fixture-b'; await flush()
  oldRead.resolve(success({ items: [] })); await flush()
  assert.equal(h.items.value.length, 3)
  const save = h.toggle(h.items.value[0]); await flush()
  h.route.path = '/other'; await flush()
  oldSave.resolve(success([])); await save
  assert.equal(h.items.value.length, 0)
  assert.equal(h.notifications.length, 0)
})

test('failed initial read retains edit gate and can be retried', async t => {
  let attempts = 0
  const h = setup(t, { read: async () => { if (++attempts === 1) throw Error('fixture'); return success({ items: rows() }) } })
  await flush(); assert.equal(h.failed.value, true)
  await h.restore(); assert.equal(h.requests.length, 1)
  await h.reload(); assert.equal(h.failed.value, false)
  assert.equal(h.items.value.length, 3)
})
