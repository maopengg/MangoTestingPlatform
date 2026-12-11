import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import { compileScript, compileTemplate, parse } from '@vue/compiler-sfc'

function compile(filename) {
  const source = fs.readFileSync(filename, 'utf8')
  const { descriptor, errors } = parse(source, { filename })
  assert.deepEqual(errors, [], filename)
  const script = compileScript(descriptor, { id: filename })
  assert.deepEqual(compileTemplate({ id: filename, filename, source: descriptor.template.content,
    compilerOptions: { bindingMetadata: script.bindings } }).errors, [], filename)
  return source
}

test('API Info retains its own revision panel and pinned dependency semantics', () => {
  const page = compile('src/views/apitest/info/details/index.vue')
  const panel = compile('src/views/apitest/info/details/components/ApiInfoVersionPanel.vue')
  for (const contract of ['<ApiInfoVersionPanel', '@select="handleApiVersionSelect"', 'apiVersionReadOnly']) {
    assert.ok(page.includes(contract), contract)
  }
  for (const contract of ['当前配置', 'createApiInfoVersion(target', '已有用例不会自动切换到新版本']) {
    assert.ok(panel.includes(contract), contract)
  }
})

test('Case version selection loads relational steps without reviving the removed JSON snapshot editor', () => {
  const page = compile('src/views/apitest/case/details/index.vue')
  const panel = compile('src/views/apitest/case/details/components/ApiCaseVersionPanel.vue')
  const config = fs.readFileSync('src/views/apitest/case/details/config.ts', 'utf8')
  for (const contract of ['applyCaseVersion(', 'step.api_info_configuration', 'step.parameters',
    'snapshotParametersByStep', 'writeDraft']) assert.ok(page.includes(contract), contract)
  for (const contract of ['getApiCaseVersions', 'getApiCaseVersionDetail', 'freezeApiCaseDraft({',
    'expected_update_time', '当前工作区，可直接编辑', '冻结后可验证该版本；不影响当前正式版本']) {
    assert.ok(panel.includes(contract), contract)
  }
  assert.ok(config.includes("key: 'api_info_release'"))
  assert.ok(!config.includes('pinned_api_info_release'))
  assert.ok(!page.includes('<ApiCaseVersionSnapshot'))
  assert.ok(!panel.includes('createApiCaseRevision('))
})
