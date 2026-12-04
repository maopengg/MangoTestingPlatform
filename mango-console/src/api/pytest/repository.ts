import { deleted, get, post, put } from '@/api/http'
import type { PytestCaseSync } from './case-types'

export interface PytestRepository {
  id: number
  name: string
  provider: string
  repo_url: string
  api_base_url?: string | null
  remote_project: string
  default_branch: string
  active_branch?: string | null
  current_commit?: string | null
  sync_status: number
  last_sync_time?: string | null
  last_sync_error?: string | null
  project_count: number
  case_count: number
  create_time?: string
  update_time?: string
  credential?: {
    auth_type: string
    username?: string | null
    configured: boolean
    create_time?: string
    update_time?: string
  } | null
}

export interface PytestRepositoryInput {
  id?: number
  name: string
  provider: string
  repo_url: string
  api_base_url: string
  remote_project: string
  default_branch: string
  credential_auth_type: string
  credential_username: string
  credential_secret: string
}

export interface PytestRepositoryConnection {
  success: true
  provider: string
  project: string
  branch_count: number
}

export interface PytestRepositoryBranch {
  name: string
  commit_hash: string | null
  protected: boolean
  default: boolean
  raw: Record<string, unknown>
}

export interface PytestRepositoryLocalInfo {
  repository_id: number
  repository_name: string
  active_branch: string
  commit_hash: string
  full_commit_hash: string
  is_dirty: boolean
  changed_files: string[]
  provider: string
  project: string
  mode: 'api'
}

export interface PytestRepositoryEntry {
  path: string
  type: 'file' | 'directory'
}

export interface PytestRepositoryTree {
  entries: PytestRepositoryEntry[]
  directory_count: number
  file_count: number
}

export interface PytestRepositoryFile {
  path: string
  content: string
}

export interface PytestRepositorySwitchResult extends PytestRepositoryLocalInfo {
  sync: {
    repository_id: number
    active_project_ids: number[]
    active_project_paths: string[]
    active_product_count: number
    inactive_case_count: number
    case_sync_results: PytestCaseSync[]
    failed_project_count: number
    failed_summaries: string[]
  }
}

export function getPytestRepositories() {
  return get<PytestRepository[]>({ url: 'pytest/repository', data: () => ({}) })
}

export function savePytestRepository(data: PytestRepositoryInput) {
  const request = data.id != null ? put : post
  return request<PytestRepository>({ url: 'pytest/repository', data: () => data })
}

export const deletePytestRepository = (id: number) =>
  deleted<null>({ url: 'pytest/repository', data: () => ({ id }) })

export const testPytestRepository = (id: number) =>
  post<PytestRepositoryConnection>({ url: 'pytest/repository/test', data: () => ({ id }) })

export const getPytestRepositoryBranches = (id: number, keyword?: string) =>
  get<PytestRepositoryBranch[]>({ url: 'pytest/repository/branches', data: () => ({ id, keyword }) })

export const getPytestRepositoryLocalInfo = (id: number) =>
  get<PytestRepositoryLocalInfo>({ url: 'pytest/repository/local-info', data: () => ({ id }) })

export const getPytestRepositoryDirectories = (id: number) =>
  get<Array<{ value: string; label: string }>>({ url: 'pytest/repository/directories', data: () => ({ id }) })

export const getPytestRepositoryTree = (id: number) =>
  get<PytestRepositoryTree>({ url: 'pytest/repository/tree', data: () => ({ id }) })

export const getPytestRepositoryFile = (id: number, path: string) =>
  get<PytestRepositoryFile>({ url: 'pytest/repository/file', data: () => ({ id, path }) })

export const pullPytestRepository = (id: number, ref?: string) =>
  post<PytestRepositoryLocalInfo>({ url: 'pytest/repository/pull', data: () => ({ id, ref }) })

export const pushPytestRepository = (id: number, message?: string) =>
  post<PytestRepositoryLocalInfo>({ url: 'pytest/repository/push', data: () => ({ id, message }) })

export const switchPytestRepositoryBranch = (id: number, branch: string) =>
  post<PytestRepositorySwitchResult>({ url: 'pytest/repository/switch-branch', data: () => ({ id, branch }) })
