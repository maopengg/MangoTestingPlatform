import test from 'node:test'
import assert from 'node:assert/strict'
import path from 'node:path'
import * as vue from 'vue'
import { harness, deferred, flush } from './helpers/case-details-harness.mjs'

const success = data => ({ code: 200, data })
const access = () => ({ role_name: 'Member', role_description: '', is_super_admin: false, unrestricted_projects: false, project_tree: [{ key: 'project:2', title: 'Project', children: [{ key: 'product:3', title: 'Product' }] }], menu_tree: [{ key: 'ui', title: 'UI', children: [{ key: 'ui.case', title: '用例' }] }], product_count: 1, menu_count: 1 })
function setup(t, api = {}, component = 'PersonalCredentialPanel') {
  const user = vue.reactive({ userId: 1, roleId: 1, token: 'fixture-one', selected_environment: 0 })
  const copied = [], queries = [], hooks = []
  let keys = 0
  const h = harness(component, component === 'PersonalAccessPanel' ? 'access,loading,load' : 'apiKey,revealed,keyLoading,copying,toggleKey,copyKey', {
    base: path.resolve('src/views/personal'),
    modules: {
      vue: { ...vue, onMounted: fn => hooks.push(fn) },
      '@/store/modules/user': { default: () => user },
      '@/store/modules/get-enum': { useEnum: () => ({ colors: ['arcoblue', 'orange', 'purple'] }) },
      '@/utils/clipboard': { writeClipboardText: async value => { copied.push(value) } },
      '@/api/user/user': {
        getCurrentUserAccess: async token => { queries.push({ token }); return api.read ? api.read() : success(access()) },
        getCurrentUserApiKey: async () => { keys++; return api.key ? api.key() : success({ api_key: 'fixture-key-only' }) },
      },
    },
  })
  t.after(h.close)
  hooks.forEach(fn => fn())
  return { ...h, user, copied, queries, keys: () => keys }
}

test('access loads independently and credentials stay lazy and hidden until explicitly requested', async t => {
  const h = setup(t);await flush()
  assert.equal(h.queries.length, 0)
  assert.equal(h.keys(), 0)
  await h.copyKey(false)
  assert.equal(h.revealed.value, false)
  assert.deepEqual(h.copied, ['fixture-key-only'])
  await h.copyKey(true)
  assert.equal(h.copied[1], 'Bearer fixture-key-only')
  assert.equal(h.keys(), 1)
  await h.toggleKey();assert.equal(h.revealed.value, true)
  await h.toggleKey();assert.equal(h.revealed.value, false)
})

test('account switch rejects late permissions and never copies a previous account credential', async t => {
  const key = deferred(), read = deferred()
  const h = setup(t, { key: () => key.promise, read: () => read.promise });await flush()
  const copying = h.copyKey(false)
  h.user.userId = 2;h.user.token = 'fixture-two';await flush()
  key.resolve(success({ api_key: 'fixture-old-key' }));await copying
  assert.equal(h.apiKey.value, '')
  assert.deepEqual(h.copied, [])
  read.resolve(success(access()));await flush()
  const permissions = setup(t, { read: () => read.promise }, 'PersonalAccessPanel');await flush();permissions.user.token='fixture-new';await flush();assert.ok(permissions.queries.some(item => item.token === 'fixture-new'))
})

test('failed key requests restore controls for retry', async t => {
  let fail = true
  const h = setup(t, { key: async () => { if(fail)throw Error('offline');return success({api_key:'fixture-retry-key'}) } })
  await flush()
  await h.toggleKey();assert.equal(h.keyLoading.value, false)
  fail = false;await h.toggleKey();assert.equal(h.revealed.value, true)
})

test('access panel parses nested project and menu trees without endpoint details', async t => {
  const h = setup(t, {}, 'PersonalAccessPanel');await flush()
  assert.equal(h.access.value.project_tree[0].children[0].title, 'Product')
  assert.equal(h.access.value.menu_tree[0].children[0].key, 'ui.case')
  assert.equal('endpoints' in h.access.value, false)
  assert.equal(h.keys(), 0)
})
