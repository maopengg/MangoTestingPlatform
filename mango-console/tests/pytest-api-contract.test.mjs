import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import ts from 'typescript'

const read = path => readFileSync(new URL(path, import.meta.url), 'utf8')
const routes = read('../../MangoServer/src/apps/auto_pytest/api/urls.py')

function load(name) {
  const calls = [], exports = {}
  const http = Object.fromEntries(['get', 'post', 'put', 'deleted'].map(method => [method, options => {
    const { url, data, silentError } = options
    calls.push([method, url, data?.(), silentError])
    return Promise.resolve({ code: 200, data: [{ key: 2, title: 'Demo' }] })
  }]))
  const dependencies = {
    '@/api/http': http,
    '@/api/option-response': { readApiOptionResponse: response => response.data },
  }
  const { outputText } = ts.transpileModule(read(`../src/api/pytest/${name}.ts`), {
    compilerOptions: { module: ts.ModuleKind.CommonJS },
  })
  new Function('exports', 'require', outputText)(exports, key => dependencies[key])
  return { api: exports, verify(method, url, params, silentError) {
    assert.deepEqual(calls.shift(), [method, url, params, silentError])
    assert.ok(routes.includes(`path("${url.replace(/^\/?pytest\//, '')}"`), url)
  } }
}

test('Pytest publication, sync and CRUD preserve their requests', async () => {
  const { api, verify } = load('case')
  for (const status of ['prepublished', 'published', 'unpublished']) {
    await api.putPytestCasePublication(7, status)
    verify('put', 'pytest/case/publication', { case_id: 7, target_status: status })
  }
  await api.getPytestCasePublicationReview(7)
  verify('get', '/pytest/case/publication/review', { case_id: 7 }, true)
  await api.postPytestCaseUpdate(3)
  verify('post', 'pytest/case/update', { project_id: 3 })
  await api.deletePytestCase(7)
  verify('deleted', 'pytest/case', { id: 7 })
})

test('Pytest source and execution preserve file kind, optimistic locking and environment zero', async () => {
  const { api, verify } = load('case')
  await api.getPytestCaseRead(7)
  verify('get', 'pytest/case/read', { id: 7, file_type: 'py' }, false)
  await api.getPytestCaseRead(7, 'feature', true)
  verify('get', 'pytest/case/read', { id: 7, file_type: 'feature' }, true)
  await api.postPytestCaseWrite(7, 'Feature: Demo', 'feature', 'ref', 'hash')
  verify('post', 'pytest/case/write', {
    id: 7, file_type: 'feature', file_content: 'Feature: Demo', expected_commit: 'ref', expected_content_hash: 'hash',
  })
  await api.getPytestCaseMethodNodes(7, true)
  verify('get', 'pytest/case/method-nodes', { id: 7 }, true)
  await api.getPytestCaseTest(7, 0)
  verify('get', 'pytest/case/test', { id: 7, test_env: 0 })
  const node = { nodeid: 'test_demo.py::TestDemo::test_example[param]', node_type: 'parameter',
    class_name: 'TestDemo', method_name: 'test_example', parameter_id: 'param' }
  await api.getPytestCaseTest(7, 0, node)
  verify('get', 'pytest/case/test', { id: 7, test_env: 0, ...node })
  await api.postPytestCaseBatch([7, '8'], 0)
  verify('post', 'pytest/case/batch', { case_id_list: [7, '8'], test_env: 0 })
})

test('Pytest project import and directory and name lookups preserve their contracts', async () => {
  const { api, verify } = load('product')
  const project = { repository_id: 4, project_path: 'demo' }
  await api.postPytestProductImport(project)
  verify('post', 'pytest/product/import', project)
  await api.deletePytestProduct(7)
  verify('deleted', 'pytest/product', { id: 7 })
  await api.getPytestProductTestDirectories(undefined, 'demo', 4)
  verify('get', 'pytest/product/test-directories', { id: undefined, project_path: 'demo', repository_id: 4 })
  assert.deepEqual(await api.getPytestProductName(3), [{ key: 2, title: 'Demo' }])
  verify('get', 'pytest/product/name', { project_product_id: 3 })
})

test('Pytest repository saves use the right method and reads and sync keep their parameters', async () => {
  const { api, verify } = load('repository')
  const repo = { name: 'Demo', repo_url: 'https://example.com/demo.git' }
  await api.savePytestRepository(repo)
  verify('post', 'pytest/repository', repo)
  await api.savePytestRepository({ ...repo, id: 4 })
  verify('put', 'pytest/repository', { ...repo, id: 4 })
  await api.getPytestRepositories()
  verify('get', 'pytest/repository', {})
  await api.getPytestRepositoryBranches(4, 'main')
  verify('get', 'pytest/repository/branches', { id: 4, keyword: 'main' })
  await api.getPytestRepositoryFile(4, 'tests/test_demo.py')
  verify('get', 'pytest/repository/file', { id: 4, path: 'tests/test_demo.py' })
  await api.pullPytestRepository(4, 'main')
  verify('post', 'pytest/repository/pull', { id: 4, ref: 'main' })
  await api.pushPytestRepository(4, 'Update tests')
  verify('post', 'pytest/repository/push', { id: 4, message: 'Update tests' })
  await api.switchPytestRepositoryBranch(4, 'main')
  verify('post', 'pytest/repository/switch-branch', { id: 4, branch: 'main' })
})
