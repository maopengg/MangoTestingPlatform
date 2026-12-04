import type { Response } from '@/api/http'
import { createDirectoryCache, createScopedDirectoryCache } from '@/utils/cache/scoped-directory-cache'
import type { ModuleNameOption, ModuleTreeNode } from './module-types'

function cacheable(response: Response) {
  const nodes = (rows: unknown): boolean => Array.isArray(rows) && rows.every(row => row &&
    typeof row === 'object' && !Array.isArray(row) &&
    ((typeof row.value === 'number' && Number.isFinite(row.value)) || (typeof row.value === 'string' && row.value.length > 0)) &&
    typeof row.label === 'string' && (row.disabled === undefined || typeof row.disabled === 'boolean') &&
    (row.children === undefined || nodes(row.children)))
  return response?.code === 200 && nodes(response.data)
}

export function createModuleDirectoryCache(now = Date.now) { return createDirectoryCache(cacheable, now) }

const names = createScopedDirectoryCache<ModuleNameOption[]>(cacheable)
const trees = createScopedDirectoryCache<ModuleTreeNode[]>(cacheable)

function directoryKey(kind: 'tree' | 'name', product: unknown) {
  const leaf = Array.isArray(product) ? product[product.length - 1] : product
  return `${kind}:${leaf == null || leaf === '' ? '__all__' : String(leaf)}`
}

export function readModuleNames(product: unknown, fetch: () => Promise<Response<ModuleNameOption[]>>, force = false) {
  return names.read(directoryKey('name', product), fetch, force)
}
export function readModuleTree(product: unknown, fetch: () => Promise<Response<ModuleTreeNode[]>>, force = false) {
  return trees.read(directoryKey('tree', product), fetch, force)
}
export function moduleDirectoryExpiresAt(kind: 'tree' | 'name', product?: unknown) {
  return (kind === 'tree' ? trees : names).expiresAt(directoryKey(kind, product))
}
export function invalidateModuleDirectoryCache() {
  names.invalidate()
  trees.invalidate()
}
