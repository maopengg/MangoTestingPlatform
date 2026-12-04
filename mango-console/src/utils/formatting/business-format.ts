interface ProjectProductPathValue {
  project_product?: ProjectProductPathValue | null
  project?: { name?: string | null } | null
  name?: string | null
}

interface ModuleNode {
  full_path?: string
  name?: string | null
  id?: unknown
  parent?: ModuleNode | null
}

interface KeyValueItem {
  key: string | number
  value: unknown
}

export function getOptionId(value: unknown) {
  if (Array.isArray(value)) {
    return value[value.length - 1] ?? null
  }
  if (value && typeof value === 'object') {
    return (value as { id?: unknown }).id ?? value ?? null
  }
  return value ?? null
}

export function formatProjectProductPath(projectProduct: ProjectProductPathValue | null | undefined) {
  if (!projectProduct) {
    return '-'
  }
  const resolvedProjectProduct = projectProduct?.project_product || projectProduct
  const projectName = resolvedProjectProduct?.project?.name
  const productName = resolvedProjectProduct?.name
  return [projectName, productName].filter(Boolean).join('/') || '-'
}

export function formatModulePath(module: ModuleNode | null | undefined) {
  if (!module) {
    return '-'
  }
  if (module.full_path) {
    return module.full_path
  }
  const parentPaths: string[] = []
  const visited = new Set<unknown>()
  let current = module
  while (current && typeof current === 'object' && !visited.has(current.id)) {
    visited.add(current.id)
    if (current.name) parentPaths.unshift(current.name)
    current = current.parent
  }
  return parentPaths.length ? parentPaths.join('/') : '-'
}

export function getEnumTagColor(
  options: ReadonlyArray<{ value: unknown }> | null | undefined,
  value: string | number | null | undefined,
  colors: string[],
  fallback = 'gray'
) {
  if (!colors.length) return fallback
  const optionIndex = (options || []).findIndex((item) => String(item.value) === String(value))
  return optionIndex >= 0 ? colors[optionIndex % colors.length] : fallback
}

export function getItemValue(items: KeyValueItem[], key: string) {
  return items.find((item) => item.key === key)?.value ?? ''
}

export function setItemValue(items: KeyValueItem[], key: string, value: unknown) {
  const item = items.find((option) => option.key === key)
  if (item) {
    item.value = value
  }
}
