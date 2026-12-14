import { inject, provide, watch, type InjectionKey } from 'vue'
import { putApiCase } from '@/api/apitest/case'
import { putApiCaseDetailedParameter } from '@/api/apitest/case-detailed-parameter'
import type { CaseWorkspaceRecord, ApiCaseScenario } from '../types'
import { createChangeAwareSave } from '@/views/apitest/case/details/utils/change-aware-save'
import type { ApiCaseDraftWrite } from '@/api/apitest/case-types'

type ParameterSave = (
  payload: Parameters<typeof putApiCaseDetailedParameter>[0]
) => Promise<Awaited<ReturnType<typeof putApiCaseDetailedParameter>> | null>
const parameterSaveKey: InjectionKey<ParameterSave> = Symbol('api-case-parameter-save')
export type DraftWrite = <T extends { data?: unknown }>(send: (values: ApiCaseDraftWrite) => Promise<T>) => Promise<T>
const draftWriteKey: InjectionKey<DraftWrite> = Symbol('api-case-draft-write')

const caseFields = [
  'name',
  'front_sql',
  'front_custom',
  'front_headers',
  'front_public',
  'front_auth_config',
  'posterior_sql',
  'callback_checks',
]
const parameterFields = [
  'headers',
  'params',
  'body_config',
  'sse_config',
  'front_sql',
  'front_func',
  'ass_general',
  'ass_sql',
  'ass_json_all',
  'ass_text_all',
  'ass_jsonpath',
  'ass_schema',
  'posterior_sql',
  'posterior_response',
  'posterior_response_text',
  'posterior_sleep',
  'posterior_func',
  'posterior_file',
]

function editableValues(record: { id?: string | number } | null, fields: string[]) {
  const values = new Map(Object.entries(record || {}))
  return { id: record?.id, ...Object.fromEntries(fields.map((key) => [key, values.get(key)])) }
}

export function useApiCaseAutoSave(
  record: () => CaseWorkspaceRecord,
  scenarios: () => ApiCaseScenario[],
  onDraftSaved?: () => void
) {
  const writeDraft: DraftWrite = async (send) => {
    const before = record()
    const expected = before.update_time
    if (!expected || !before.draft_version_id) throw new Error('草稿已失效，请刷新后再保存')
    const response = await send({ expected_update_time: expected, release_id: before.draft_version_id })
    const next = response.data
    const current = record()
    if (current.id === before.id && current.update_time === expected) {
      if (next && typeof next === 'object') {
        const value = next as Record<string, unknown>
        const timestamp = value.expected_update_time ?? value.update_time
        if (typeof timestamp === 'string') current.update_time = timestamp
      }
      onDraftSaved?.()
    }
    return response
  }
  const caseSave = createChangeAwareSave(payload => writeDraft(values => putApiCase({ ...payload, ...values })))
  const parameterSave = createChangeAwareSave(payload =>
    writeDraft(values => putApiCaseDetailedParameter({ ...payload, ...values })))
  watch(record, (value) => caseSave.seed(editableValues(value, caseFields)), {
    immediate: true,
    flush: 'sync',
  })
  watch(
    scenarios,
    (values) =>
      values.forEach((value) => parameterSave.seed(editableValues(value, parameterFields))),
    { immediate: true, flush: 'sync' }
  )
  provide(parameterSaveKey, parameterSave.save)
  provide(draftWriteKey, writeDraft)
  return { saveCase: caseSave.save, saveParameter: parameterSave.save, writeDraft }
}

export function useApiCaseParameterSave() {
  return inject(parameterSaveKey, putApiCaseDetailedParameter)
}

export function useApiCaseDraftWrite(): DraftWrite {
  const write = inject(draftWriteKey)
  if (!write) throw new Error('缺少 API 用例草稿上下文')
  return write
}
