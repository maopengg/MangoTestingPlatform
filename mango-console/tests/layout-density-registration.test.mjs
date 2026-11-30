import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import ts from 'typescript'
import * as vue from 'vue'

test('extracted density adapters keep defaults and scale nested columns, overlays and avatars once', () => {
  const table = { props: { columnResizable: {}, scrollbar: {} } }
  const exports = {}
  let scale = 2
  const source = readFileSync('src/layouts/adapters/density-components.ts', 'utf8')
  const code = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText
  new Function('exports', 'require', code)(exports, name => {
    if (name === 'vue') return vue
    if (name === '@/hooks/app/useDisplayDensity') return { scaleDensityLength: value => typeof value === 'number' ? value * scale : value }
    return { default: table }
  })
  const components = new Map()
  exports.setupArcoTableDefaults()
  exports.registerDensityComponents({ component: (name, component) => components.set(name, component) })
  assert.equal(table.props.columnResizable.default, true)
  assert.deepEqual(table.props.scrollbar.default(), { type: 'embed' })
  assert.deepEqual([...components.keys()], ['a-table', 'a-table-column', 'a-modal', 'a-drawer', 'a-avatar'])
  const attrs = { columns: [{ width: 100, children: [{ width: 50 }] }], scroll: { x: 900, y: 300 } }
  const render = components.get('a-table').setup(null, { attrs, slots: {} })
  let vnode = render()
  assert.equal(vnode.props.columns[0].width, 200)
  assert.equal(vnode.props.columns[0].children[0].width, 100)
  assert.deepEqual(vnode.props.scroll, { x: 1800, y: 600 })
  assert.equal(attrs.columns[0].width, 100)
  scale = 1.5
  vnode = render()
  assert.equal(vnode.props.columns[0].width, 150)
  for (const name of ['a-modal', 'a-drawer']) {
    const renderOverlay = components.get(name).setup(null, { attrs: { width: 560 }, slots: {} })
    assert.equal(renderOverlay().props.width, 840)
  }
  assert.equal(components.get('a-avatar').setup(null, { attrs: { size: 40 }, slots: {} })().props.size, 60)
})
