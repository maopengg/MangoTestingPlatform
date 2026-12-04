import { resolveSearchFilterOptions } from '../search-filter-options'

type SearchFilterItem = {
  key: string
  value?: unknown
  optionItems?: unknown[]
}
type SearchOption = { value: unknown; label: string; disabled?: boolean }

const enumKeys: Record<string, string> = {
  status: 'task_status',
  level: 'case_level',
  scenario_layer: 'api_case_scenario_layer',
  scenario_type: 'api_case_scenario_type',
  scenario_tags: 'api_case_scenario_tag',
  execution_configuration: 'api_case_configuration_filter',
}

export function resolveApiCaseSearchOptions(
  item: SearchFilterItem,
  userList: unknown[],
  enumStore: Record<string, unknown[]>
) {
  const options = resolveSearchFilterOptions(item, userList, enumStore, enumKeys, [
    'case_people',
    'update_user',
  ]) as SearchOption[]
  if (item.key === 'status') return options.map((option) =>
    String(option.value) === '2' ? { ...option, label: '待测试' } : option)
  if (item.key !== 'execution_configuration') return options
  const selected = new Set(Array.isArray(item.value) ? item.value.map(String) : [])
  return options.map((option) => {
    const key = String(option.value)
    const opposite = key.startsWith('has_') ? key.replace(/^has_/, 'no_') : key.replace(/^no_/, 'has_')
    return { ...option, disabled: selected.has(opposite) }
  })
}
