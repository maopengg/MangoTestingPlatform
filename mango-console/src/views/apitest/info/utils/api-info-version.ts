import type { ApiInfoVersionRow } from '@/api/apitest/info-version-types'
import type { ApiOption } from '@/api/option-response'

export function getApiInfoVersionLabel(item: ApiInfoVersionRow) {
  return `${item.version_label}${item.status === 'published' ? '（当前已发布）' : ''}`
}

export function getApiInfoPublicationMeta(
  status: 'unpublished' | 'published' | 'draft_changed',
  versionLabel: string | null,
  releaseStatusOptions: ApiOption[] = []
) {
  const published = status === 'published' || status === 'draft_changed'
  const label = releaseStatusOptions.find(option => option.value === (published ? 'published' : 'draft'))?.label
    || (published ? '已发布' : '编辑态')
  return { label: published && versionLabel ? `${label} ${versionLabel}` : label,
    color: published ? 'green' : 'blue' }
}

export function getApiInfoRequestSnapshot(payload: Record<string, unknown>) {
  const source = payload
  const fields = ['method', 'url', 'headers', 'params', 'body_type', 'body_config', 'ass_schema']
  return Object.fromEntries(
    fields
      .filter((field) => Object.prototype.hasOwnProperty.call(source, field))
      .map((field) => [field, source[field]])
  )
}
