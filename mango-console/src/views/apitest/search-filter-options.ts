export function resolveSearchFilterOptions(
  item: Record<string, unknown>,
  userList: Record<string, unknown>[],
  enumStore: Record<string, Record<string, unknown>[]>,
  enumKeys: Record<string, string>,
  userKeys: string[]
) {
  if (userKeys.includes(item.key as string)) return userList
  const enumKey = enumKeys[item.key as string]
  if (enumKey) return enumStore[enumKey] || []
  return Array.isArray(item.optionItems) ? (item.optionItems as Record<string, unknown>[]) : []
}
