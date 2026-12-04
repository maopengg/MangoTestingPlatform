import { deleted, get, post, put } from '@/api/http'

import type {
  PytestCaseBatchChanges, PytestCaseBatchResult, PytestCaseCreate, PytestCaseInference,
  PytestCaseQuery, PytestCaseRecord, PytestCaseSaved, PytestCaseSync, PytestCaseUpdate,
  PytestDirectoryNode, PytestDirectoryQuery, PytestDispatchRecord, PytestId as CaseId,
  PytestPublicationReview, PytestPublicationStatus as PublicationStatus,
} from './case-types'
import type { PytestRepositoryLocalInfo } from './repository'
export type PytestFileType = 'py' | 'feature'

export interface PytestExecutionTarget {
  nodeid?: string
  node_type?: 'file' | 'class' | 'method' | 'parameter'
  class_name?: string | null
  method_name?: string
  parameter_id?: string | null
}

export interface PytestMethodNode extends Required<PytestExecutionTarget> {
  line_number: number | null
}

interface PytestMethodNodeRecord extends PytestMethodNode {
  file_path: string
  node_type: 'method'
  parameter_id: null
  display_name: string
}

interface PytestSourceFile {
  path: string
  content: string
  commit_hash: string | null
  content_hash: string
}

export const postPytestCase = (data: PytestCaseCreate) =>
  post<PytestCaseSaved>({ url: 'pytest/case', data: () => data })

export const deletePytestCase = (id: CaseId) =>
  deleted<null>({ url: 'pytest/case', data: () => ({ id }) })

export const getPytestCase = (data: PytestCaseQuery) =>
  get<PytestCaseRecord[]>({ url: 'pytest/case', data: () => data })

export const putPytestCase = (data: PytestCaseUpdate) =>
  put<PytestCaseSaved>({ url: 'pytest/case', data: () => data })

export const putPytestCasePublication = (caseId: number, targetStatus: PublicationStatus) =>
  put<{ id: number; publication_status: PublicationStatus; asset_status: number }>({
    url: 'pytest/case/publication',
    data: () => ({ case_id: caseId, target_status: targetStatus }),
  })

export const getPytestCasePublicationReview = (id: number) =>
  get<PytestPublicationReview>({
    url: '/pytest/case/publication/review',
    data: () => ({ case_id: id }),
    silentError: true,
  })

export const postPytestCaseUpdate = (projectId: number) =>
  post<PytestCaseSync>({
    url: 'pytest/case/update',
    data: () => ({ project_id: projectId }),
  })

export const getPytestCaseRead = (id: CaseId, fileType: PytestFileType = 'py', silentError = false) =>
  get<PytestSourceFile & { repository_id: number }>({
    url: 'pytest/case/read',
    data: () => ({ id, file_type: fileType }),
    silentError,
  })

export function postPytestCaseWrite(
  id: number,
  fileContent: string,
  fileType: PytestFileType = 'py',
  expectedCommit?: string,
  expectedContentHash?: string
) {
  return post<PytestSourceFile & { git_status: PytestRepositoryLocalInfo & { file_path: string } }>({
    url: 'pytest/case/write',
    data: () => ({
      id, file_content: fileContent, file_type: fileType,
      expected_commit: expectedCommit, expected_content_hash: expectedContentHash,
    }),
  })
}

export const getPytestCaseTest = (id: CaseId, testEnv: number, target: PytestExecutionTarget = {}) =>
  get<PytestDispatchRecord>({
    url: 'pytest/case/test',
    data: () => ({ id, test_env: testEnv, ...target }),
  })

export const postPytestCaseBatch = (caseIds: CaseId[], testEnv: number) =>
  post<PytestCaseBatchResult>({
    url: 'pytest/case/batch',
    data: () => ({ case_id_list: caseIds, test_env: testEnv }),
  })

export const getPytestCaseMethodNodes = (id: CaseId, silentError = false) =>
  get<PytestMethodNodeRecord[]>({ url: 'pytest/case/method-nodes', data: () => ({ id }), silentError })

export const getPytestCaseDirectoryTree = (data: PytestDirectoryQuery) =>
  get<PytestDirectoryNode[]>({ url: 'pytest/case/directory-tree', data: () => data })

export const putPytestCaseModule = (data: { case_ids: number[]; module_id: number }) =>
  put<{ updated_count: number; module: { id: number; name: string; full_path: string } }>({ url: 'pytest/case/module', data: () => data })

export const putPytestCaseBatchUpdate = (data: { updates: Array<{ id: number; changes: PytestCaseBatchChanges }> }) =>
  put<{ updated_count: number }>({ url: 'pytest/case/batch-update', data: () => data })

export const postPytestCaseAiInfer = (data: { case_ids: number[] }) =>
  post<PytestCaseInference>({ url: 'pytest/case/ai-infer', data: () => data })
