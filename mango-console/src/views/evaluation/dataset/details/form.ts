import { cloneLosslessJson } from '@/utils/serialization/lossless-json'
import type { EvaluationJsonObject, EvaluationJsonValue } from '@/api/evaluation/shared-types'
import type { EvaluationDatasetItemCreate } from '@/api/evaluation/dataset-types'
import type { DatasetItem, DatasetItemForm } from '../types'

export function createItemForm(
  versionId: number | null = null,
  record?: DatasetItem
): DatasetItemForm {
  return {
    id: record?.id,
    version_id: versionId,
    input_text: JSON.stringify(record?.input_data ?? {}),
    expected_text: JSON.stringify(record?.expected_output ?? {}),
    context_text: JSON.stringify(record?.context ?? {}),
    tags_text: (record?.tags || []).join(','),
    priority: record?.priority || 'P1',
    weight: record?.weight == null ? 1 : Number(record.weight),
    enabled: record?.enabled ?? true,
    grading_config: cloneLosslessJson(
      record?.grading_config ?? { schema_version: 1, mode: 'inherit', graders: [] }
    ),
    scenario: cloneLosslessJson(record?.scenario ?? { group_key: '', order: 0, turns: [] }),
    data_source: cloneLosslessJson(record?.data_source ?? { kind: 'manual' }),
  }
}

export function itemPayload(form: DatasetItemForm): EvaluationDatasetItemCreate & { id?: number } {
  const { binding, ...source } = cloneLosslessJson(form.data_source)
  const projectProductId = binding?.project_product_id
  const resourceId = binding?.ref_id
  if (binding && (projectProductId === undefined || resourceId === undefined))
    throw new Error('请选择当前条目的数据来源资源')
  const input: EvaluationJsonValue = JSON.parse(form.input_text)
  const expected: EvaluationJsonObject = JSON.parse(form.expected_text)
  const context: EvaluationJsonObject = JSON.parse(form.context_text || '{}')
  return {
    id: form.id,
    input_data: input,
    expected_output: expected,
    context: context,
    tags: form.tags_text
      .split(',')
      .map((item) => item.trim())
      .filter(Boolean),
    priority: form.priority || 'P1',
    weight: form.weight ?? 1,
    enabled: form.enabled,
    grading_config: cloneLosslessJson(form.grading_config),
    scenario: cloneLosslessJson(form.scenario),
    data_source: {
      ...source,
      ...(binding && projectProductId !== undefined && resourceId !== undefined
        ? { binding: { ...binding, project_product_id: projectProductId, ref_id: resourceId } }
        : binding === null ? { binding: null } : {}),
    },
  }
}
