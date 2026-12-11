import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import test from 'node:test'
import ts from 'typescript'
import { parse } from '@vue/compiler-sfc'
import * as vue from 'vue'
import * as vueRouter from 'vue-router'

const routeSource = fs.readFileSync(new URL('../../../src/router/index.ts', import.meta.url), 'utf8')
const routeAst = ts.createSourceFile('index.ts', routeSource, ts.ScriptTarget.Latest, true)
const declaration = routeAst.statements.find((statement) =>
  ts.isVariableStatement(statement) && statement.declarationList.declarations.some(
    (item) => item.name.getText(routeAst) === 'extraRoutes'
  )
)
const routeExports = {}
const emptyPage = { render: () => null }
new Function('exports', 'Layout', ts.transpileModule(declaration.getText(routeAst), {
  compilerOptions: { module: ts.ModuleKind.CommonJS },
}).outputText)(routeExports, emptyPage)

const menuSource = fs.readFileSync(new URL('../../../src/store/modules/help.ts', import.meta.url), 'utf8')
const menuAst = ts.createSourceFile('help.ts', menuSource, ts.ScriptTarget.Latest, true)
const transformMenu = menuAst.statements.find((statement) =>
  ts.isFunctionDeclaration(statement) && statement.name?.text === 'transfromMenu'
)
const menuExports = {}
new Function('exports', ts.transpileModule(transformMenu.getText(menuAst), {
  compilerOptions: { module: ts.ModuleKind.CommonJS },
}).outputText)(menuExports)

const permissionStore = vue.reactive({ getPermissionSideBar: [] })
const userStore = vue.reactive({ userId: 1, roleId: 1, selected_environment: 1 })
const layoutSource = (file) =>
  fs.readFileSync(new URL(`../../../src/layouts/${file}`, import.meta.url), 'utf8')
const transpile = (source) => ts.transpileModule(source, {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
}).outputText
const viewKey = {}
new Function('exports', transpile(fs.readFileSync(
  new URL('../../../src/router/view-key.ts', import.meta.url), 'utf8'
)))(viewKey)
const routeViewState = {}
new Function('exports', 'require', transpile(layoutSource('route-view-state.ts')))(routeViewState, (name) => {
  if (name === 'vue') return vue
  if (name === 'vue-router') return vueRouter
  if (name === '@/store/modules/user') return { default: () => userStore }
  if (name === '@/router/view-key') return viewKey
  throw new Error(`Unexpected dependency: ${name}`)
})
const breadcrumbSource = fs.readFileSync(
  new URL('../../../src/layouts/breadcrumb/index.vue', import.meta.url), 'utf8'
)
const { descriptor } = parse(breadcrumbSource)
const breadcrumbExports = {}
new Function('exports', 'require', ts.transpileModule(descriptor.script.content, {
  compilerOptions: { module: ts.ModuleKind.CommonJS },
}).outputText)(breadcrumbExports, (name) => {
  if (name === 'vue') return vue
  if (name === 'vue-router') return vueRouter
  if (name === '@/store/modules/help') return menuExports
  if (name === '@/store/modules/permission') return { default: () => permissionStore }
  if (name === '../route-view-state') return routeViewState
  throw new Error(`Unexpected dependency: ${name}`)
})

const mainSource = parse(layoutSource('Main.vue')).descriptor
const mainExports = {}
new Function('exports', 'require', transpile(mainSource.script.content))(mainExports, (name) => {
  if (name === 'vue') return vue
  if (name === './route-view-state') return routeViewState
  if (name === '@/store/modules/cached-routes') return { default: () => ({ cachedRoutes: [] }) }
  if (name === '@/router/view-key') return viewKey
  throw new Error(`Unexpected dependency: ${name}`)
})
const main = {
  ...mainExports.default,
  render: vue.compile(mainSource.template.content),
}

function detach(node) {
  if (!node.parent) return
  const siblings = node.parent.children
  siblings.splice(siblings.indexOf(node), 1)
  node.parent = null
}
const renderer = vue.createRenderer({
  createElement: (tag) => ({ tag, children: [] }),
  createText: (text) => ({ text }),
  createComment: (text) => ({ text }),
  insert(node, parent, anchor) {
    detach(node)
    const index = anchor ? parent.children.indexOf(anchor) : parent.children.length
    parent.children.splice(index, 0, node)
    node.parent = parent
  },
  remove: detach,
  setText(node, text) { node.text = text },
  setElementText(node, text) { node.text = text },
  parentNode: (node) => node.parent,
  nextSibling: (node) => node.parent?.children[node.parent.children.indexOf(node) + 1],
  patchProp() {},
})

function routeRecords(routes, parent = '/') {
  return routes.map((route) => ({
    ...route,
    path: path.posix.resolve(parent, route.path),
    component: emptyPage,
    children: route.children ? routeRecords(route.children, path.posix.resolve(parent, route.path)) : [],
  }))
}

const staticRoutes = routeRecords(routeExports.extraRoutes)
const details = staticRoutes.flatMap((route) => route.children)
  .filter((route) => route.meta?.breadcrumbParentPath)

function menuItem(path, title, meta = {}) {
  return { path, component: emptyPage, meta: { title, ...meta } }
}

async function mountBreadcrumb(path, menu, extraRoutes = []) {
  permissionStore.getPermissionSideBar = menu
  const router = vueRouter.createRouter({
    history: vueRouter.createMemoryHistory(),
    routes: [...staticRoutes, ...extraRoutes, { path: '/:pathMatch(.*)*', redirect: '/404' },
      { path: '/404', component: emptyPage }],
  })
  await router.push({ path, query: { id: '4428' } })
  const app = renderer.createApp({ ...breadcrumbExports.default, render: () => null })
  app.use(router)
  const instance = app.mount({ children: [] })
  return { router, instance, unmount: () => app.unmount() }
}

for (const { path: detailPath, meta } of details) {
  const listPath = meta.breadcrumbParentPath
  test(`${detailPath} uses the visible menu trail and links to ${listPath}`, async () => {
    const list = menuItem(listPath, '侧栏列表名')
    const menu = [{ ...menuItem('/menu-group', '侧栏分组名'), children: [list] }]
    const { router, instance, unmount } = await mountBreadcrumb(detailPath, menu, [list])
    try {
      assert.deepEqual(instance.breadcrumbs.map(({ label }) => label), ['侧栏分组名', '侧栏列表名', meta.title])
      assert.deepEqual(instance.breadcrumbs.map(({ path }) => path), [undefined, listPath, undefined])
      instance.handleSelect(listPath)
      await new Promise((resolve) => setImmediate(resolve))
      assert.equal(router.currentRoute.value.path, listPath)
      assert.deepEqual(router.currentRoute.value.query, {})
      assert.deepEqual(instance.breadcrumbs.map(({ label }) => label), ['侧栏分组名', '侧栏列表名'])
      assert.equal(instance.breadcrumbs.at(-1).path, undefined)
    } finally {
      unmount()
    }
  })
}

test('detail parent destinations exist in the backend menu catalog', () => {
  const catalog = fs.readFileSync(
    new URL('../../../../MangoServer/src/apps/system/services/catalog/menu.py', import.meta.url), 'utf8'
  )
  for (const { meta: { breadcrumbParentPath } } of details) {
    assert.ok(catalog.includes(`"${breadcrumbParentPath}"`), `Missing menu route: ${breadcrumbParentPath}`)
  }
})

test('the API workbench follows sidebar renames and role visibility without navigating', async () => {
  const list = menuItem('/apitest/info/index', '接口管理')
  const group = { ...menuItem('/apitest', 'API自动化'), children: [list] }
  const { instance, unmount } = await mountBreadcrumb('/apitest/info/details', [group])
  try {
    const labels = () => instance.breadcrumbs.map(({ label }) => label)
    assert.deepEqual(labels(), ['API自动化', '接口管理', '服务调用工作台'])

    permissionStore.getPermissionSideBar[0].meta.title = '接口自动化'
    permissionStore.getPermissionSideBar[0].children[0].meta.title = '接口目录'
    assert.deepEqual(labels(), ['接口自动化', '接口目录', '服务调用工作台'])

    permissionStore.getPermissionSideBar[0].children[0].meta.hidden = true
    assert.deepEqual(labels(), ['服务调用工作台'])
  } finally {
    unmount()
  }
})

for (const [path, groupPath, groupTitle, title] of [
  ['/timing/fire-record/index', '/timing', '任务调度', '触发记录'],
  ['/system/system-jobs/index', '/system', '系统运维', '系统定时任务'],
  ['/system/error-record/index', '/system', '系统运维', '系统异常记录'],
]) {
  test(`${path} follows its own sidebar item`, async () => {
    const menu = [{ ...menuItem(groupPath, groupTitle), children: [menuItem(path, title)] }]
    const { instance, unmount } = await mountBreadcrumb(path, menu)
    try {
      assert.deepEqual(instance.breadcrumbs.map(({ label }) => label), [groupTitle, title])
    } finally {
      unmount()
    }
  })
}

test('a single-child menu uses the same collapsed title as the sidebar', async () => {
  const home = menuItem('/index/home', '首页')
  const menu = [{ ...menuItem('/index', '首页分组', { isSingle: true }), children: [home] }]
  const { instance, unmount } = await mountBreadcrumb(home.path, menu, [home])
  try {
    assert.deepEqual(instance.breadcrumbs.map(({ label }) => label), ['首页'])
  } finally {
    unmount()
  }
})

async function verifyListReturn(listPath, detailPath) {
  const detail = details.find(({ path }) => path === detailPath)
  let mounts = 0
  let state
  let otherSearch
  const list = {
    ...menuItem(listPath, '测试用例'),
    component: {
      setup() {
        mounts++
        state = vue.reactive({ page: 1, pageSize: 20, filter: '', tab: 'all' })
        const route = vueRouter.useRoute()
        vue.watch(() => route.fullPath, () => { state.page = 1 }, { flush: 'sync' })
        return () => vue.h('div', String(state.page))
      },
    },
  }
  permissionStore.getPermissionSideBar = [
    { ...menuItem('/list-group', '菜单分组'), children: [list] },
  ]
  const router = vueRouter.createRouter({
    history: vueRouter.createMemoryHistory(),
    routes: [
      list,
      detail,
      { path: '/other', component: { setup() { otherSearch = vue.ref(''); return () => null } } },
      { path: '/redirect/:path(.*)*', component: emptyPage },
    ],
  })
  const source = `${listPath}?project_product=42`
  await router.push(source)
  let breadcrumb
  let menuTarget
  let viewCache
  const app = renderer.createApp({
    setup() {
      routeViewState.provideRouteViewState()
      return () => [
        vue.h(main),
        vue.h({ ...breadcrumbExports.default, render: () => null }, {
          ref: (instance) => { breadcrumb = instance },
        }),
        vue.h({ setup() {
          viewCache = routeViewState.useRouteViewState()
          menuTarget = viewCache.menuTarget
          return () => null
        } }),
      ]
    },
  })
  app.use(router)
  app.mount({ children: [] })
  try {
    Object.assign(state, { page: 8, pageSize: 50, filter: 'regression', tab: 'published' })
    await router.push({ path: detail.path, query: { id: '42' } })
    await vue.nextTick()
    breadcrumb.handleSelect(listPath)
    await new Promise((resolve) => setImmediate(resolve))
    assert.equal(router.currentRoute.value.fullPath, source)
    assert.equal(mounts, 1)
    assert.deepEqual({ ...state }, { page: 8, pageSize: 50, filter: 'regression', tab: 'published' })

    await router.push(detail.path)
    await new Promise((resolve) => {
      const remove = router.afterEach(() => { remove(); resolve() })
      router.back()
    })
    await vue.nextTick()
    assert.equal(router.currentRoute.value.fullPath, source)
    assert.equal(mounts, 1)
    assert.equal(state.page, 8)

    await router.push(detail.path)
    await router.push('/other')
    otherSearch.value = 'second page filter'
    await router.push(detail.path)
    await vue.nextTick()
    breadcrumb.handleSelect(listPath)
    await new Promise((resolve) => setImmediate(resolve))
    assert.equal(router.currentRoute.value.fullPath, source)
    assert.equal(mounts, 1)
    assert.equal(state.filter, 'regression')
    assert.equal(state.tab, 'published')

    await router.push('/other')
    assert.equal(otherSearch.value, 'second page filter')
    await router.push(menuTarget(listPath))
    assert.equal(router.currentRoute.value.fullPath, source)
    assert.equal(state.filter, 'regression')

    const previousView = viewCache.activeView.value
    await router.replace(`/redirect${source}`)
    await vue.nextTick()
    assert.equal(router.currentRoute.value.path, `/redirect${listPath}`)
    assert.equal(menuTarget(listPath), listPath)
    assert.equal(viewCache.activeView.value, undefined)
    await router.replace(source)
    await vue.nextTick()
    assert.notEqual(viewCache.activeView.value, previousView)
    assert.equal(mounts, 2)
    assert.deepEqual({ ...state }, { page: 1, pageSize: 20, filter: '', tab: 'all' })
    await router.push('/other')
    assert.equal(otherSearch.value, 'second page filter')
    await router.push(menuTarget(listPath))

    state.page = 5
    await router.push(detail.path)
    userStore.roleId++
    await vue.nextTick()
    breadcrumb.handleSelect(listPath)
    await new Promise((resolve) => setImmediate(resolve))
    assert.equal(mounts, 3)
    assert.equal(state.page, 1)
  } finally {
    app.unmount()
    userStore.roleId = 1
  }
}

for (const [listPath, detailPath] of [
  ['/apitest/case/index', '/apitest/case/details'],
  ['/report/index', '/report/system/details'],
]) {
  test(`${listPath} restores its page, page size, filters and source URL after returning from detail`,
    () => verifyListReturn(listPath, detailPath))
}
