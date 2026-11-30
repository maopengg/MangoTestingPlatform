import test from 'node:test'
import assert from 'node:assert/strict'
import { resolveApiCaseSearchOptions } from '../../../../src/views/apitest/case/api-case-search-filter-options'

const users = [{ value: 1, label: '张三' }]
const enumStore = {
  task_status: [{ value: 1, label: '已完成' }, { value: 2, label: '待开始' }],
  case_level: [{ value: 2, label: 'P2' }],
  api_case_scenario_type: [{ value: 3, label: '功能' }],
}

test('负责人和更新人始终使用用户列表', () => {
  assert.equal(
    resolveApiCaseSearchOptions({ key: 'case_people', optionItems: [] }, users, enumStore),
    users
  )
  assert.equal(
    resolveApiCaseSearchOptions({ key: 'update_user', optionItems: [] }, users, enumStore),
    users
  )
})

test('空 optionItems 不覆盖枚举选项', () => {
  assert.deepEqual(
    resolveApiCaseSearchOptions({ key: 'status', optionItems: [] }, users, enumStore),
    [{ value: 1, label: '已完成' }, { value: 2, label: '待测试' }]
  )
  assert.equal(
    resolveApiCaseSearchOptions({ key: 'level', optionItems: [] }, users, enumStore),
    enumStore.case_level
  )
  assert.equal(
    resolveApiCaseSearchOptions({ key: 'scenario_type', optionItems: [] }, users, enumStore),
    enumStore.api_case_scenario_type
  )
})

test('静态筛选项保留自身选项', () => {
  const options = [{ value: 'published', label: '已发布' }]
  assert.equal(
    resolveApiCaseSearchOptions(
      { key: 'publication_status', optionItems: options },
      users,
      enumStore
    ),
    options
  )
})
