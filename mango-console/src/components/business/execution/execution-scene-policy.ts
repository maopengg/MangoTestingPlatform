export interface ExecutionSceneConstraints {
  exclusive_tags: string[]
  exclusive_pairs: string[][]
  description: string
}

export function readExecutionSceneConstraints(value: unknown): ExecutionSceneConstraints | null {
  if (!value || typeof value !== 'object') return null
  const row = value as Record<string, unknown>
  const strings = (items: unknown): items is string[] => Array.isArray(items) && items.every(item => typeof item === 'string')
  if (!strings(row.exclusive_tags) ||
      !Array.isArray(row.exclusive_pairs) || !row.exclusive_pairs.every(pair => strings(pair) && pair.length === 2) ||
      typeof row.description !== 'string') return null
  return { exclusive_tags: [...row.exclusive_tags],
    exclusive_pairs: row.exclusive_pairs.map(pair => [...pair]), description: row.description }
}

export function executionSceneConflict(tags: string[], rules: ExecutionSceneConstraints | null): string[] {
  if (!rules) return []
  const values = [...new Set(tags)]
  if (values.length > 1) {
    const exclusive = values.find(value => rules.exclusive_tags.includes(value))
    if (exclusive) return [exclusive, ...values.filter(value => value !== exclusive)]
  }
  return rules.exclusive_pairs.find(pair => pair.every(value => values.includes(value))) || []
}
