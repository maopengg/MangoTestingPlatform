import { readApiOptionResponse, type ApiOption } from '@/api/option-response'
import { deleted, get, post, put } from '@/api/http'
import type { ExecutionResultSummary } from '@/api/system/reports/execution-result-types'
import type * as InfoContract from './info-types'

export function postApiImportUrl(data: InfoContract.ApiInfoCurlImport) {
  return post<InfoContract.ApiInfoDetail>({
    url: '/api/info/import/api',
    data: () => {
      return data
    },
  })
}

export type ApiInfoNameOption = ApiOption & {
  published_revision_id?: string | number | null
  published_version_label?: string | null
  disabled?: boolean
}

export function getApiInfoName(moduleId: string | number) {
  return get<ApiInfoNameOption[]>({
    url: '/api/info/name',
    data: () => {
      return {
        module_id: moduleId,
      }
    },
  }).then(readApiOptionResponse)
}

export function getApiInfo(data: InfoContract.ApiInfoListQuery) {
  return get<InfoContract.ApiInfoListRecord[]>({
    url: '/api/info',
    losslessJson: true,
    data: () => {
      return data
    },
  })
}

export async function getApiInfoOptions(projectProductId: number | string, isCurrent: () => boolean = () => true) {
  const items: InfoContract.ApiInfoListRecord[] = []
  const seen = new Set<string>()
  const pageSize = 200
  for (let page = 1; isCurrent(); page += 1) {
    const response = await getApiInfo({ project_product: projectProductId, summary: true, page, pageSize })
    if (!isCurrent()) return []
    const batch = response.data || []
    const fresh = batch.filter((item) => !seen.has(String(item.id)))
    fresh.forEach((item) => seen.add(String(item.id)))
    items.push(...fresh)
    if (!fresh.length || batch.length < pageSize || items.length >= Number(response.totalSize)) break
  }
  return items
}

export function getApiInfoBoundCases(id: number | string) {
  return get<InfoContract.ApiInfoBoundCase[]>({
    url: '/api/info/bound/cases',
    data: () => {
      return {
        id,
      }
    },
  })
}

export function postApiInfo(data: InfoContract.ApiInfoCreate) {
  return post<InfoContract.ApiInfoDetail>({
    url: '/api/info',
    losslessJson: true,
    data: () => {
      return data
    },
  })
}

export function putApiInfo(data: InfoContract.ApiInfoUpdate) {
  return put<InfoContract.ApiInfoDetail>({
    url: '/api/info',
    losslessJson: true,
    data: () => {
      return data
    },
  })
}

export function deleteApiInfo(id: number | string | Array<number | string>) {
  return deleted<null>({
    url: '/api/info',
    data: () => {
      return {
        id: id,
      }
    },
  })
}

export function getApiInfoExecutionParameters(target: { id: number | string; revision_id?: number; release_id?: number }) {
  return get<{ variables: string[] }>({ url: '/api/info/execution/parameters', data: () => target })
}

export function getApiCaseInfoRun(id: number | string[] | string, testObj: number | string, version?: InfoContract.ApiInfoExecutionVersion, runtimeParameters?: Record<string, unknown>) {
  return post<ExecutionResultSummary>({
    url: '/api/info/test',
    data: () => {
      return {
        id: id,
        test_env: testObj,
        ...(version || {}),
        runtime_parameters: runtimeParameters || {},
      }
    },
  })
}

export function postApiInfoBatchRun(
  apiItems: Array<{ api_info_id: number | string; api_info_release_id: number | string }>,
  testEnv: number | string,
  runtimeParameters?: Record<string, unknown>
) {
  return post<{ total: number; success_count: number; fail_count: number; results: ExecutionResultSummary[] }>({
    url: '/api/info/batch',
    data: () => ({
      api_items: apiItems,
      test_env: testEnv,
      runtime_parameters: runtimeParameters || {},
    }),
  })
}

export function putSetSchema(id: number) {
  return put<never>({
    url: '/api/info/schema',
    data: () => {
      return {
        id: id,
      }
    },
  })
}

export function postApiUploadApi(file?: File) {
  const formData = new FormData()
  if (file) {
    formData.append('file', file)
  }

  return post<null>({
    url: '/api/upload/api',
    data: () => formData,
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  })
}

export function getGrpcServices(data: InfoContract.GrpcDefinitionQuery) {
  return get<InfoContract.GrpcServiceDefinition[]>({
    url: '/api/grpc/service',
    data: () => data,
  })
}

export function getGrpcMethods(data: InfoContract.GrpcDefinitionQuery) {
  return get<InfoContract.GrpcMethodDefinition[]>({
    url: '/api/grpc/method',
    data: () => data,
  })
}

export function postGrpcMethodSync(data: { grpc_service_id: number | string } | { service_id: number | string }) {
  return post<InfoContract.GrpcMethodSyncResult>({
    url: '/api/grpc/method/sync',
    data: () => data,
  })
}

export function postGrpcMethodImportApiInfo(data: InfoContract.GrpcMethodImport) {
  return post<InfoContract.GrpcMethodImportResult>({
    url: '/api/grpc/method/import/api-info',
    data: () => data,
  })
}
