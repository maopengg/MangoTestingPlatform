import type { ApiCaseRelease, ApiCaseVersionDetail } from '@/types/apitest/case-version'

export interface ApiCaseExecutionVersion {
  releaseId: number | null
  label: string
  readOnly: boolean
  executable?: boolean
}

export function toApiCaseCurrentExecutionVersion(): ApiCaseExecutionVersion {
  return { label: '当前配置', releaseId: null, readOnly: false, executable: true }
}

export function getApiCaseRevisionLabel(item: ApiCaseRelease): string {
  if (item.version_no) return `V${item.version_no}`
  return item.status === 'prepublished' ? `预发布 #${item.id}` : `冻结 #${item.id}`
}

export function toApiCaseExecutionVersion(item: ApiCaseRelease): ApiCaseExecutionVersion {
  return {
    releaseId: item.id,
    label: getApiCaseRevisionLabel(item),
    readOnly: item.status !== 'draft',
    executable: item.status !== 'retired',
  }
}

export function getApiCaseRevisionStats(detail: ApiCaseVersionDetail) {
  return {
    stepCount: detail.steps.length,
    scenarioCount: detail.steps.reduce((count, step) => count + step.parameters.length, 0),
  }
}
