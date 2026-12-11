import { loadFeedbackModule } from './helpers/load-feedback-modules.mjs'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { runInNewContext } from 'node:vm'
import ts from 'typescript'

function transpile(path) {
  const source = readFileSync(new URL(path, import.meta.url), 'utf8')
  return ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText
}
const recoverySource = transpile('../src/utils/recovery/asset-load-recovery.ts')
const guardSource = transpile('../src/router/guard/index.ts')

function harness() {
  const exports = {}, listeners = {}, prompts = [], reports = []
  class Script { constructor(src) { this.src = src } }
  class Link { constructor(href) { this.href = href } }
  const routeErrors = []
  const router = { onError: listener => routeErrors.push(listener) }
  let reloads = 0, now = 0
  const runtime = {
    Error, URL,
    Date: { now: () => now },
    HTMLScriptElement: Script,
    HTMLLinkElement: Link,
    window: {
      location: { origin: 'https://example.com', reload: () => { reloads++ } },
      addEventListener: (name, listener) => { listeners[name] = listener },
    },
    require(name) {
      if (name === '@arco-design/web-vue') return { Modal: { warning: config => prompts.push(config) } }
      if (name === '@/utils/recovery/system-error-reporter') return { reportFrontendError: (...args) => reports.push(args) }
      { if (['@/utils/request/load-error', '@/utils/request/api-response'].includes(name)) return loadFeedbackModule(name); throw new Error(`Unexpected dependency: ${name}`) }
    },
  }
  runInNewContext(recoverySource, { ...runtime, exports })
  exports.setupAssetLoadRecovery(router)
  const guards = {}
  runInNewContext(guardSource, {
    exports: guards,
    require(name) {
      if (['./cached', './flexMainHeight', './permission'].includes(name)) return { default() {} }
      throw new Error(`Unexpected router guard dependency: ${name}`)
    },
  })
  guards.default()
  return {
    prompts, reports,
    routeError: (error, to) => routeErrors.forEach(listener => listener(error, to)),
    resourceError: (url, type = Script) => listeners.error({ target: new type(url) }),
    rejection: reason => listeners.unhandledrejection({ reason }),
    Link,
    tick: amount => { now += amount },
    get reloads() { return reloads },
  }
}

test('module failures offer recovery but never reload without confirmation', () => {
  const h = harness()
  for (const message of [
    'Failed to fetch dynamically imported module: https://example.com/assets/index.abcdef12.js',
    'error loading dynamically imported module',
    'Importing a module script failed.',
    'Unable to preload CSS for /assets/index.abcdef12.css',
  ]) h.routeError(new TypeError(message))
  assert.equal(h.prompts.length, 1)
  assert.equal(h.reloads, 0)
  assert.equal(h.reports.length, 4)
  assert.match(h.prompts[0].content, /未保存/)
  assert.equal(h.prompts[0].hideCancel, true)
  assert.equal(h.prompts[0].closable, false)
  assert.equal(h.prompts[0].maskClosable, false)
  assert.equal(h.prompts[0].escToClose, false)
  assert.equal(h.prompts[0].cancelText, undefined)
  h.prompts[0].onOk()
  assert.equal(h.reloads, 1)
})

test('same-origin hashed JS and CSS resource failures offer one deduplicated prompt', () => {
  const h = harness()
  h.resourceError('https://example.com/assets/index.abcdef12.js')
  h.resourceError('https://example.com/assets/index.abcdef12.css', h.Link)
  h.rejection(new Error('Failed to fetch dynamically imported module'))
  assert.equal(h.prompts.length, 1)
  h.prompts[0].onClose()
  h.resourceError('/assets/index.abcdef12.js')
  assert.equal(h.prompts.length, 1)
  h.tick(60_000)
  h.resourceError('/assets/index.abcdef12.js')
  assert.equal(h.prompts.length, 2)
  assert.equal(h.reloads, 0)
})

test('other router errors are reported without presenting the asset recovery prompt', () => {
  const h = harness()
  h.routeError(new Error('Cannot convert undefined or null to object'), { fullPath: '/broken-route' })
  h.rejection(new Error('Network Error'))
  h.resourceError('https://example.org/assets/index.abcdef12.js')
  h.resourceError('/uploads/image.png')
  h.resourceError('/api/system/tasks')
  h.resourceError('/assets/index.abcdef12.png')
  assert.equal(h.prompts.length, 0)
  assert.equal(h.reports.length, 1)
  assert.equal(h.reports[0][1], 'router:/broken-route')
  assert.equal(h.reloads, 0)
})
