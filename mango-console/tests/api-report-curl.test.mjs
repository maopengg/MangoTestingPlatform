import assert from 'node:assert/strict'
import { execFile } from 'node:child_process'
import { once } from 'node:events'
import { readFileSync } from 'node:fs'
import { createServer } from 'node:http'
import path from 'node:path'
import test from 'node:test'
import { promisify } from 'node:util'
import { gzipSync } from 'node:zlib'
import ts from 'typescript'
import { ref } from 'vue'
import { parse } from '@vue/compiler-sfc'
import { deferred, harness } from './helpers/case-details-harness.mjs'

function curlHook(writeText, options = {}) {
  const messages = [], exports = {}
  const source = readFileSync('src/hooks/apitest/useScenarioCurl.ts', 'utf8')
  const code = ts.transpileModule(source, { compilerOptions: {
    module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022,
  } }).outputText
  new Function('exports', 'require', 'navigator', 'window', 'document', code)(exports,
    name => name === 'vue' ? { ref } : { Message: {
      success: value => messages.push(['success', value]), error: value => messages.push(['error', value]),
    } }, { clipboard: { writeText } }, { isSecureContext: options.secure !== false }, options.document)
  return { ...exports.useScenarioCurl(), messages }
}

test('报告 cURL 复用实际请求快照，包含请求头、查询参数、JSON 和 shell 转义', async () => {
  const copies = [], h = curlHook(async value => copies.push(value))
  await h.copyScenarioCurl({ result_data: {
    request: { method: 'post', url: 'https://example.com/api', headers: { ignored: 'old' } },
    response: { request_headers: { 'X-Example': "it's" }, request_params: { page: 0 },
      request_body: { enabled: false, name: '示例' } },
  } })
  assert.match(copies[0], /--request 'POST' 'https:\/\/example.com\/api\?page=0'/)
  assert.ok(copies[0].includes("--header 'X-Example: it'\\''s'"))
  assert.ok(copies[0].includes('--data-raw \'{"enabled":false,"name":"示例"}\''))
  assert.equal(copies[0].includes('ignored'), false)
  assert.deepEqual(h.messages, [['success', '复制 cURL 成功']])
  assert.equal(h.copying.value, false)
})

test('沿用 multipart 文件和普通表单字段生成方式', async () => {
  const copies = [], h = curlHook(async value => copies.push(value))
  await h.copyScenarioCurl({ result_data: { request: { method: 'POST', url: 'https://example.com/upload',
    request_files: { file: '/tmp/example.txt' }, request_body: { note: 'example' } } } })
  assert.ok(copies[0].includes("--form 'file=@/tmp/example.txt'"))
  assert.ok(copies[0].includes("--form 'note=example'"))
})

function apiInfoCurl(defaultHeaders, testObjects = []) {
  const exports = {}
  const source = readFileSync('src/views/apitest/info/composables/useApiInfoCurl.ts', 'utf8')
  const code = ts.transpileModule(source, { compilerOptions: {
    module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022,
  } }).outputText
  new Function('exports', 'require', code)(exports, name => {
    if (name === '@/api/apitest/headers') return { getApiHeaders: async () => ({ data: defaultHeaders }) }
    if (name === '@/api/system/resources/test-object') return { getUserTestObject: async () => ({ data: testObjects }) }
    if (name === '@/utils/serialization/lossless-json') return { stringifyLosslessJson: JSON.stringify }
    return {}
  })
  return exports.buildApiInfoCurl
}

test('接口 cURL 支持新地址配置的默认地址和旧 value 地址', async () => {
  const record = { method: 0, url: '/download/template', project_product: { id: 3 }, headers: {} }
  for (const [target, expected] of [
    [{ auto_type: 0, value: '', target_config: { default: 'https://example.com', selector: '', mapping: {} } }, 'https://example.com'],
    [{ auto_type: 0, value: 'https://example.org', target_config: { default: 'https://example.com' } }, 'https://example.org'],
    [{ auto_type: 2, value: 'https://example.net' }, 'https://example.net'],
    [{ auto_type: 0, value: '', target_config: { default: 'https://example.com', selector: 'tenant_id', mapping: { special: 'https://example.net' } } }, 'https://example.com'],
  ]) {
    const command = await apiInfoCurl([], [target])(record, 0)
    assert.ok(command.includes(`'${expected}/download/template'`))
    assert.match(command, /--compressed/)
  }
})

test('接口 cURL 不猜测租户映射，也不误报缺少默认地址为多服务冲突', async () => {
  const record = { method: 0, url: '/download/template', project_product: 3, headers: {} }
  await assert.rejects(apiInfoCurl([], [{ auto_type: 0, value: '', target_config: {
    selector: 'tenant_id', mapping: { special: 'https://example.net' },
  } }])(record, 0), /依赖运行时变量且未配置默认地址/)
  await assert.rejects(apiInfoCurl([], [{ auto_type: 0, value: '' }])(record, 0), /未配置 API 服务地址/)
  for (const targets of [[], [{ auto_type: 0, value: 'https://example.com' }, { auto_type: 2, value: 'https://example.org' }]]) {
    await assert.rejects(apiInfoCurl([], targets)(record, 0), /没有唯一的 API 服务地址/)
  }
})

test('绝对 URL 不依赖测试环境地址，非 API 服务不参与唯一性判断', async () => {
  const record = { method: 0, url: '/download/template', project_product: 3, headers: {} }
  const targets = [{ auto_type: 1, value: 'not-an-api-address' },
    { auto_type: 0, value: '', target_config: { default: 'https://example.com' } }]
  assert.match(await apiInfoCurl([], targets)(record, 0), /https:\/\/example.com\/download\/template/)
  assert.match(await apiInfoCurl([], [])({ ...record, url: 'https://example.org/absolute' }, null), /https:\/\/example.org\/absolute/)
})

test('报告及接口管理复制的命令可直接读取 gzip 和普通 JSON', async t => {
  const payload = { ok: true, name: '示例' }
  const body = JSON.stringify(payload), requests = []
  const server = createServer((request, response) => {
    requests.push(request.headers)
    response.setHeader('Content-Type', 'application/json')
    if (request.url === '/gzip') {
      response.setHeader('Content-Encoding', 'gzip')
      response.end(gzipSync(body))
    } else response.end(body)
  })
  t.after(() => new Promise(resolve => server.close(resolve)))
  server.listen(0, '127.0.0.1')
  await once(server, 'listening')
  const base = `http://127.0.0.1:${server.address().port}`
  const copies = [], hook = curlHook(async value => copies.push(value))
  const build = apiInfoCurl([{ key: 'ACCEPT-ENCODING', value: 'identity' }, { key: 'X-Example', value: 'default' }])
  for (const route of ['/gzip', '/plain']) {
    const url = base + route
    await hook.copyScenarioCurl({ result_data: { request: { method: 'GET', url }, response: {
      request_headers: [{ key: 'Accept-Encoding', value: 'identity' }, { key: 'X-Example', value: 'report' }],
    } } })
    for (const [command, header] of [
      [copies.at(-1), 'report'],
      [await build({ method: 0, url, project_product: 1 }, null), 'default'],
    ]) {
      assert.equal(command.match(/(?:^|\s)--compressed(?=\s|$)/g)?.length, 1)
      assert.doesNotMatch(command, /accept-encoding\s*:/i)
      const { stdout, stderr } = await promisify(execFile)('/bin/sh', ['-c', command], { timeout: 5000 })
      assert.deepEqual(JSON.parse(stdout), payload)
      assert.doesNotMatch(stderr, /Binary output/)
      assert.match(requests.at(-1)['accept-encoding'], /gzip/i)
      assert.equal(requests.at(-1)['x-example'], header)
    }
  }
})

test('接口配置显式请求头同样去除 Accept-Encoding，SSE 保持原有选项', async () => {
  const command = await apiInfoCurl([])({
    url: 'https://example.com/events', method: 0, protocol_type: 'sse',
    headers: { 'aCcEpT-EnCoDiNg': 'identity' },
  }, null)
  assert.match(command, /--compressed --no-buffer --request 'GET'/)
  assert.match(command, /--header 'Accept: text\/event-stream'/)
  assert.doesNotMatch(command, /accept-encoding\s*:/i)
})

test('配置 cURL 保留运行时变量，复制后只提示成功', async () => {
  const exports = {}, copies = [], messages = []
  const code = ts.transpileModule(readFileSync('src/views/apitest/info/composables/useApiInfoCurl.ts', 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
  }).outputText
  new Function('exports', 'require', 'navigator', 'window', code)(exports, name => {
    if (name === 'vue') return { ref }
    if (name === '@arco-design/web-vue') return { Message: {
      success: value => messages.push(['success', value]),
      warning: value => messages.push(['warning', value]),
      error: value => messages.push(['error', value]),
    } }
    if (name === '@/utils/serialization/lossless-json') return {
      stringifyLosslessJson: JSON.stringify, cloneLosslessJson: structuredClone,
    }
    return {}
  }, { clipboard: { writeText: async value => copies.push(value) } }, { isSecureContext: true })
  const hook = exports.useApiInfoCurl()
  await hook.copyApiInfoCurl({ id: 1, method: 1, url: 'https://example.com/query',
    headers: { tenant_id: '${{tenant_id}}', Cookie: '${{token}}' },
    body_type: 'json', body_config: { source_type: 'value', body: { id: '${{business_id}}' } },
  }, 0)
  assert.equal(copies.length, 1)
  for (const variable of ['tenant_id', 'token', 'business_id']) {
    assert.ok(copies[0].includes('${{' + variable + '}}'))
  }
  assert.deepEqual(messages, [['success', '复制 cURL 成功']])
  assert.equal(hook.copyingId.value, null)
})

test('复制 loading 防重复，剪贴板失败释放状态，缺少请求 URL 不复制', async () => {
  const pending = deferred(), copies = [], h = curlHook(value => { copies.push(value); return pending.promise })
  const item = { result_data: { request: { method: 'GET', url: 'https://example.com/one' } } }
  const first = h.copyScenarioCurl(item)
  assert.equal(h.copying.value, true)
  await h.copyScenarioCurl(item); assert.equal(copies.length, 1)
  pending.reject(Error('clipboard rejected')); await first
  assert.equal(h.copying.value, false); assert.equal(h.messages[0][0], 'error')
  await h.copyScenarioCurl({ result_data: {} })
  assert.equal(copies.length, 1); assert.match(h.messages[1][1], /暂无实际请求 URL/)
})

test('非安全上下文使用已有 textarea 复制回退', async () => {
  let selected = false, removed = false
  const textarea = { value: '', style: {}, setAttribute() {}, select() { selected = true } }
  const h = curlHook(() => assert.fail('不应使用安全剪贴板'), { secure: false, document: {
    createElement: () => textarea, body: { appendChild() {}, removeChild() { removed = true } },
    execCommand: command => command === 'copy',
  } })
  await h.copyScenarioCurl({ result_data: { request: { method: 'GET', url: 'https://example.com' } } })
  assert.equal(selected, true); assert.equal(removed, true)
  assert.match(textarea.value, /^curl /); assert.equal(h.messages[0][0], 'success')
})

test('公共报告 tab extra 使用当前选中原始结果，不沿用上一次场景', async () => {
  const filename = path.resolve('src/components/reports/ApiTestReport.vue'), copies = [], copying = ref(false)
  const first = { request: { url: 'https://example.com/one' } }
  const h = harness('ApiTestReport', 'copyCurl,copying', { filename, props: { resultData: first }, modules: {
    '@/hooks/apitest/useScenarioCurl': { useScenarioCurl: () => ({ copying, copyScenarioCurl: item => copies.push(item) }) },
  } })
  try {
    await h.copyCurl()
    h.props.resultData = { request: { url: 'https://example.com/two' } }
    await h.copyCurl()
    assert.equal(copies[0].result_data.request.url, 'https://example.com/one')
    assert.equal(copies[1].result_data.request.url, 'https://example.com/two')
    assert.equal(h.copying, copying)
    const template = parse(readFileSync(filename, 'utf8')).descriptor.template.content
    assert.match(template, /<template #extra>[\s\S]*?:loading="copying"[\s\S]*?@click="copyCurl"[\s\S]*?复制 cURL/)
  } finally { h.close() }
})

test('ApiInfo 历史不猜 GET，使用已保存的方法和请求响应生成 cURL', async () => {
  const copies = [], h = curlHook(async value => copies.push(value))
  await h.copyScenarioCurl({ requireRecordedMethod: true, result_data: { response: {
    url: 'https://example.com/query', request_method: 'POST', request_headers: { 'X-Example': 'saved' },
    request_params: { page: 0 }, request_body: { active: false },
  } } })
  assert.match(copies[0], /--request 'POST' 'https:\/\/example.com\/query\?page=0'/)
  assert.match(copies[0], /--data-raw '\{"active":false\}'/)
  await h.copyScenarioCurl({ requireRecordedMethod: true, result_data: { response: { url: 'https://example.com/old' } } })
  assert.equal(copies.length, 1)
  assert.match(h.messages.at(-1)[1], /历史结果未记录请求方法/)
})

test('ApiInfo 历史隐藏断言指标和页签但保留缓存，默认打开响应', () => {
  const filename = path.resolve('src/components/reports/ApiTestReport.vue')
  const h = harness('ApiTestReport', 'activeTab,copyCurl', { filename,
    props: { kind: 'api_info', resultData: { status: 1, response: { code: 200 } } },
    modules: { '@/hooks/apitest/useScenarioCurl': { useScenarioCurl: () => ({ copying: ref(false), copyScenarioCurl: item => item }) } },
  })
  try {
    assert.equal(h.activeTab.value, 'response')
    assert.equal(h.copyCurl().requireRecordedMethod, true)
    const template = parse(readFileSync(filename, 'utf8')).descriptor.template.content
    assert.match(template, /v-if="kind !== 'api_info'"[^>]*>[\s\S]*?<span>断言结果/)
    assert.match(template, /<a-tab-pane\s+v-if="kind !== 'api_info'"\s+key="assertion"/)
    assert.match(template, /key="cache"\s+title="缓存数据"/)
  } finally { h.close() }
})

test('协议失败保留跳过原因，关联 ID 只读取明确白名单且不泄露凭据', () => {
  const filename = path.resolve('src/components/reports/ApiTestReport.vue')
  const h = harness('ApiTestReport', 'resultData,correlationIds', { filename, props: { resultData: {
    status: 0, failure_category: 'protocol_call_failed', protocol_status: 'HTTP 500',
    posterior_skipped_reason: '已跳过响应后置处理和业务断言。',
    assertion_skipped_reason: '已跳过响应后置处理和业务断言。',
    response: { code: 500, json: null, headers: { 'X-Request-ID': 'request-example',
      'xlog': 'log-example', Authorization: 'example-secret', 'Set-Cookie': 'example-session',
      'x-trace-id': { secret: 'not-an-id' }, 'x-log-id': 'invalid\nvalue' } },
  } } })
  assert.deepEqual(h.correlationIds.value, [
    { name: 'x-request-id', value: 'request-example' }, { name: 'xlog', value: 'log-example' },
  ])
  assert.equal(h.resultData.value.failure_category, 'protocol_call_failed')
  assert.equal(h.resultData.value.protocol_status, 'HTTP 500')
  assert.equal(h.resultData.value.posterior_skipped_reason, '已跳过响应后置处理和业务断言。')
  h.close()
})
