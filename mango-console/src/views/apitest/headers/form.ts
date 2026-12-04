import { getOptionId } from '@/utils/formatting/business-format'
import type { ApiHeaderCreate } from '@/api/apitest/header-types'
import type { HeaderDraft, HeaderEntityId, HeaderRecord } from './types'

export function createHeaderDraft(
  record?: HeaderRecord,
  product: HeaderEntityId | null = null
): HeaderDraft {
  return {
    project_product: record ? record.project_product?.id ?? null : product,
    key: record?.key ?? '',
    value: record?.value ?? '',
  }
}

export function headerPayload(draft: HeaderDraft): ApiHeaderCreate | null {
  const product: unknown = getOptionId(draft.project_product)
  if (typeof product !== 'number' && typeof product !== 'string') return null
  return {
    project_product: product,
    key: draft.key,
    value: draft.value,
  }
}
