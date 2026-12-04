import type { Response } from '@/api/http'
import type { ApiOption } from '@/api/option-response'
import { createScopedDirectoryCache } from '@/utils/cache/scoped-directory-cache'

const directory = createScopedDirectoryCache<ApiOption[]>(response => response?.code === 200 &&
  Array.isArray(response.data) && response.data.every(row => row && typeof row === 'object' &&
    ((typeof row.value === 'number' && Number.isFinite(row.value)) || (typeof row.value === 'string' && row.value.length > 0)) &&
    typeof row.label === 'string'))

export function readUserNames(fetch: () => Promise<Response<ApiOption[]>>, force = false): Promise<Response<ApiOption[]>> {
  return directory.read('user-names', fetch, force)
}
export function invalidateUserNames() { directory.invalidate() }
