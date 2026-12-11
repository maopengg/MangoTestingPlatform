import test from 'node:test'
import assert from 'node:assert/strict'
import { loadModule } from './helpers/auth-config-harness.mjs'
import { deferred } from './helpers/case-details-harness.mjs'

const config = loadModule('src/components/overlays/onboarding/config.ts')
const row = (value, key = config.guideKey) => ({ key, value })
const response = (data, claimed_keys = []) => ({ code: 200, data, claimed_keys })
function setup(overrides = {}) {
  const errors = [], writes = [], state = { identity: 'user-1', saved: null }
  const { createFirstLoginGuide } = loadModule('src/hooks/app/useFirstLoginGuide.ts', {
    '@/components/overlays/onboarding/config': config,
    '@/utils/request/load-error': { reportLoadError: (...args) => errors.push(args) },
  })
  const guide = createFirstLoginGuide({ identity: () => state.identity,
    read: async () => response(state.saved ? [state.saved] : []),
    write: async (value, page) => {
      const key = config.guideConfigKey(page)
      writes.push(value);state.saved = row(value, key);return response([state.saved], [key])
    },
    ...overrides,
  })
  return { guide, errors, writes, state }
}

test('configuration requests bind the issuing session', () => {
  const requests = []
  const api = loadModule('src/api/user/user.ts', {
    '@/api/http': { get: options => requests.push(options), put: options => requests.push(options) }, './user-name-cache': {},
  })
  api.getUserConfig(undefined, { token: 'fixture-session-a' })
  api.updateUserConfig([], { token: 'fixture-session-a' })
  assert.ok(requests.every(request => request.headers.Authorization === 'fixture-session-a'))
})

test('true is persisted before opening and subsequent visits never reopen', async () => {
  const task = deferred(), h = setup({write: () => task.promise})
  const pending = h.guide.initialize();await Promise.resolve()
  assert.equal(h.guide.visible.value, false)
  task.resolve(response([row(true)], [config.guideKey]));await pending
  assert.equal(h.guide.visible.value, true)
  assert.equal(h.guide.phase.value, 'steps')
  h.state.saved = row(true);h.guide.reset();await h.guide.initialize()
  assert.equal(h.guide.visible.value, false)
})

test('completion and dismissal are local and never write additional configuration', async () => {
  for (const status of ['completed', 'dismissed']) {
    const h = setup();await h.guide.initialize();h.guide.finish(status)
    assert.deepEqual(h.writes, [true])
    assert.equal(h.guide.visible.value, status === 'completed')
    h.guide.finish('dismissed');assert.equal(h.guide.visible.value, false)
  }
})

test('existing true and legacy objects suppress automatic display; false remains eligible', async () => {
  for (const value of [true, null, {}, { status:'presented' }, {status:'completed'}]) {
    const h = setup({read: async () => response([row(value)])});await h.guide.initialize()
    assert.equal(h.guide.visible.value, false);assert.equal(h.writes.length, 0)
  }
  const h = setup({read: async () => response([row(false)])});await h.guide.initialize()
  assert.equal(h.guide.visible.value, true)
})

test('a missing test-object preference on an existing account opens that guide once', async () => {
  const key = config.guideConfigKey('test_object')
  const h = setup()
  await h.guide.initialize(response([row(true)]), 'test_object')
  assert.equal(h.guide.visible.value, true)
  assert.deepEqual(h.state.saved, row(true, key))
  h.guide.reset()
  await h.guide.initialize(response([row(true), h.state.saved]), 'test_object')
  assert.equal(h.guide.visible.value, false)
  assert.deepEqual(h.writes, [true])
})

test('only the winner of an atomic claim opens and each view checks once', async () => {
  const task = deferred(), h = setup({write: () => task.promise})
  const pending = h.guide.initialize();await h.guide.initialize()
  task.resolve(response([row(true)], []));await pending
  assert.equal(h.guide.visible.value, false);assert.equal(h.errors.length, 0)
})

test('account changes and logout reject stale read and claim responses', async () => {
  const read = deferred(), h = setup({read: () => read.promise})
  const pending = h.guide.initialize();h.state.identity = 'user-2';h.guide.reset()
  read.resolve(response([row(false)]));await pending;assert.equal(h.writes.length, 0)
  const write = deferred(), other = setup({write: () => write.promise})
  const saving = other.guide.initialize();await Promise.resolve()
  other.state.identity = '';other.guide.reset()
  write.resolve(response([row(true)], [config.guideKey]));await saving
  assert.equal(other.guide.visible.value, false)
})

test('read and save failures do not open or loop, and missing claim metadata fails closed', async () => {
  for (const read of [async()=>{throw Error('offline')},async()=>({code:403}),async()=>response([42])]) {
    const h=setup({read});await h.guide.initialize();await h.guide.initialize()
    assert.equal(h.guide.visible.value,false);assert.equal(h.errors.length,1)
  }
  for (const write of [async()=>{throw Error('offline')},async()=>({code:200,data:[row(true)]})]) {
    const h=setup({write});await h.guide.initialize();assert.equal(h.guide.visible.value,false)
  }
})

test('supplied initial snapshot is reused without GET', async () => {
  const h=setup({read:()=>{throw Error('unexpected GET')}});await h.guide.initialize(response([row(false)]))
  assert.equal(h.guide.visible.value,true);assert.equal(h.errors.length,0)
})

test('each feature stores only a boolean and clearing one leaves other features learned', async () => {
  const moduleGuide = config.guideConfigKey('api_coverage')
  const records = new Map([[config.guideKey, false], [moduleGuide, false]])
  const h=setup({read:async()=>response([...records].map(([key,value])=>row(value,key))),write:async(value,page)=>{
    const key=config.guideConfigKey(page),first=records.get(key)!==true
    records.set(key,value);return response([...records].map(([key,value])=>row(value,key)),first?[key]:[])
  }})
  await h.guide.initialize(undefined,'home');h.guide.finish('completed');h.guide.reset()
  await h.guide.initialize(undefined,'api_coverage');assert.equal(h.guide.visible.value,true)
  assert.equal(records.get(config.guideConfigKey('home')),true)
  h.guide.reset();await h.guide.initialize(undefined,'home');assert.equal(h.guide.visible.value,false)
  records.delete(moduleGuide);h.guide.reset();await h.guide.initialize(undefined,'api_coverage')
  assert.equal(h.guide.visible.value,true);assert.equal(records.get(config.guideConfigKey('home')),true)
  assert.equal(config.pageGuideSteps('home').length,5)
  assert.ok(config.pageGuideSteps('home').some(step=>step.targets.includes('personal-center')))
  assert.ok(config.pageGuideSteps('api_coverage').some(step=>step.prompt))
  assert.equal(config.isGuideConfigKey('first_login_guide_mcp'),false)
  assert.equal(config.guidePage('/personal/info'),undefined)
})

test('the approved 18 pages have their own guides and sibling routes do not consume them', () => {
  const paths = [
    '/index/home', '/config/product/index', '/config/test-object/index',
    '/apitest/module-coverage/index', '/apitest/info/details', '/apitest/case/index', '/apitest/case/details',
    '/uitest/page/elements', '/uitest/page/steps/details', '/uitest/case/details',
    '/pytest/repository/index', '/pytest/product/index', '/pytest/case/index',
    '/report/system/details', '/timing/tasks/index', '/data-factory/template/preview',
    '/perf/scenario/details', '/evaluation/case/details',
  ]
  const pages = paths.map(config.guidePage)
  assert.equal(new Set(pages).size, 18)
  for (const page of pages) {
    assert.ok(page)
    assert.ok(config.isGuideConfigKey(config.guideConfigKey(page)))
    assert.ok(config.pageGuideSteps(page).length >= 2)
  }
  for (const path of ['/report/index', '/report/details', '/uitest/page/index', '/uitest/page-steps/index', '/apitest/case/details-extra']) {
    assert.equal(config.guidePage(path), undefined)
  }
})
