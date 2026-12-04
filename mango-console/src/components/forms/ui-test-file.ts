export const UI_UPLOAD_FILE_METHODS = new Set(['w_upload_files'])

export function isUiUploadFileParam(methodKey: unknown, fieldKey: unknown) {
  return UI_UPLOAD_FILE_METHODS.has(String(methodKey || '')) && String(fieldKey || '') === 'file_path'
}

export function buildUiUploadFileExpression(fileId: string | number) {
  return `\${{get_file_by_id(${fileId})}}`
}

export function buildUiUploadFileValue(file: Record<string, unknown>) {
  return {
    file_id: file.id,
    file_name: file.name,
    download_url: file.download_url || '',
    local_path: buildUiUploadFileExpression(file.id as string | number),
  }
}

export function buildUiUploadFileCascaderValue(fileId: string | number) {
  return `file:${fileId}`
}

export function extractUiUploadFileKey(value: unknown): string {
  if (value && typeof value === 'object') {
    const record = value as Record<string, unknown>
    return String(record.file_id || record.id || record.file_name || record.name || '')
  }
  if (typeof value !== 'string') return ''
  const idMatch = value.match(/^\$\{\{get_file_by_id\((.*)\)\}\}$/)
  if (idMatch) return idMatch[1]
  if (value.startsWith('file:')) return value.replace('file:', '')
  const match = value.match(/^\$\{\{get_file\((.*)\)\}\}$/)
  return match ? match[1] : value
}

function normalizeProjectProductId(projectProduct: unknown): string {
  if (projectProduct && typeof projectProduct === 'object') {
    const record = projectProduct as Record<string, unknown>
    return String(record.id || '')
  }
  return String(projectProduct || '')
}

export function buildUiUploadFileCascaderOptions(
  projectProducts: Record<string, unknown>[],
  files: Record<string, unknown>[]
): Record<string, unknown>[] {
  const fileGroups = new Map<string, Record<string, unknown>[]>()
  ;(files || []).forEach((file) => {
    if (!file?.id || !file?.name) return
    const productId = normalizeProjectProductId(file.project_product)
    if (!productId) return
    if (!fileGroups.has(productId)) fileGroups.set(productId, [])
    fileGroups.get(productId)?.push(file)
  })

  return (projectProducts || [])
    .map((project) => {
      const projectChildren = ((project.children as Record<string, unknown>[]) || [])
        .map((product) => {
          const productId = String(product.value)
          const fileChildren = ((fileGroups.get(productId) || []) as Record<string, unknown>[]).map((file) => ({
            label: `${file.name}（ID:${file.id}）`,
            value: buildUiUploadFileCascaderValue(file.id as string | number),
            fileValue: buildUiUploadFileValue(file),
            fileId: file.id,
            fileName: file.name,
            isLeaf: true,
          }))
          if (!fileChildren.length) return null
          return {
            label: product.label as string,
            value: `product:${productId}`,
            children: fileChildren,
          }
        })
        .filter(Boolean)
      if (!projectChildren.length) return null
      return {
        label: project.label as string,
        value: `project:${String(project.value)}`,
        children: projectChildren,
      }
    })
    .filter(Boolean)
}

export function normalizeUiUploadFileValue(value: unknown, _options: unknown[]) {
  if (!value) return value
  const rawKey = extractUiUploadFileKey(value)
  return rawKey ? buildUiUploadFileCascaderValue(rawKey) : value
}

export function getUiUploadFileValueFromCascader(
  value: unknown,
  options: Record<string, unknown>[]
): unknown {
  const target = Array.isArray(value) ? value[value.length - 1] : value
  const walk = (items: Record<string, unknown>[]): Record<string, unknown> | null => {
    for (const item of items || []) {
      if (item.value === target && item.fileValue) return item.fileValue as Record<string, unknown>
      const child = walk((item.children as Record<string, unknown>[]) || [])
      if (child) return child
    }
    return null
  }
  return walk(options) || value
}
