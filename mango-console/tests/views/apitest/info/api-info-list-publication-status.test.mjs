import assert from 'node:assert/strict'
import fs from 'node:fs'
import { fileURLToPath } from 'node:url'
import { loadModule, getFormItems } from '../../../helpers/auth-config-harness.mjs'

function read(relativePath) {
  return fs.readFileSync(fileURLToPath(new URL(relativePath, import.meta.url)), 'utf8')
}

const configSource = read('../../../../src/views/apitest/info/config.ts')
const pageSource = read('../../../../src/views/apitest/info/index.vue')

for (const contract of ["title: '发布状态'", "key: 'publication_status'"]) {
  assert.ok(configSource.includes(contract), `interface table config must include ${contract}`)
}

for (const contract of [
  "item.key === 'publication_status'",
  'getApiInfoPublicationMeta(',
  'record.published_version_label',
  'enumStore.api_info_release_status',
]) {
  assert.ok(pageSource.includes(contract), `interface table must include ${contract}`)
}

const { getApiInfoPublicationMeta } = loadModule('src/views/apitest/info/utils/api-info-version.ts')
assert.deepEqual(getApiInfoPublicationMeta('unpublished', null), { label: '编辑态', color: 'blue' })
assert.deepEqual(getApiInfoPublicationMeta('draft_changed', 'V3'), { label: '已发布 V3', color: 'green' })
assert.equal(getApiInfoPublicationMeta('published', 'V3',
  [{ value: 'published', label: '枚举发布标签' }]).label, '枚举发布标签 V3')

const { createConditionItems } = loadModule('src/views/apitest/info/config.ts', {
  '@/utils/search/search-condition': loadModule('src/utils/search/search-condition.ts'),
  '@/components/table/config/id-search': { createIdSearchValue: () => '' },
  '@arco-design/web-vue': { Message: {} },
  '@/hooks/table/table': { useTableIndexColumn: () => ({ width: 100 }), useTableColumn: columns => columns },
  '@/components/table/config/update-user': {
    createUpdateUserCondition: () => ({ key: 'update_user', type: 'select', value: [] }),
    updateUserColumn: () => ({ width: 110 }),
  },
})
const items = createConditionItems()
const publication = items.find(item => item.key === 'publication_status')
assert.equal(publication.label, '发布状态')
assert.equal(publication.multiple, true)
assert.deepEqual(publication.optionItems, [
  { label: '编辑态', value: 'unpublished' },
  { label: '已发布', value: 'published' },
])
publication.value = ['unpublished', 'published']
assert.equal(getFormItems(items).publication_status__in, 'unpublished,published')
publication.reset()
assert.equal(getFormItems(items).publication_status__in, null)

console.log('api info list publication status contract passed')
