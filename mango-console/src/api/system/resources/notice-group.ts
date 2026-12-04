import { deleted, get, post, put } from '@/api/http'
import type { ProjectCatalogRecord } from '@/api/system/projects/catalog-types'
import type { UserReference } from '@/api/user/profile-types'

export interface NoticeGroupRecord {
  id: number
  name: string
  project: number
  update_user: number | null
  create_time: string
  update_time: string
  mail: string[]
  feishu: string | null
  dingding: string | null
  work_weixin: string | null
}

export interface NoticeGroupOption { value: number; label: string }

export interface NoticeGroupListRecord extends Omit<NoticeGroupRecord, 'project' | 'update_user'> {
  project: ProjectCatalogRecord
  update_user: UserReference | null
}

export interface NoticeGroupQuery {
  id?: number | string
  name?: string
  project?: number | string
  page?: number
  pageSize?: number
}

export interface NoticeGroupCreate {
  name: string
  project: number | string
  mail?: string[]
  feishu?: string | null
  dingding?: string | null
  work_weixin?: string | null
}

export type NoticeGroupUpdate = Partial<NoticeGroupCreate> & { id: number | string }

export function getSystemNotice(data: NoticeGroupQuery) {
  return get<NoticeGroupListRecord[]>({
    url: '/system/notice',
    data: () => {
      return data
    },
  })
}

export function postSystemNotice(data: NoticeGroupCreate) {
  return post<NoticeGroupRecord>({
    url: '/system/notice',
    data: () => {
      return data
    },
  })
}

export function putSystemNotice(data: NoticeGroupUpdate) {
  return put<NoticeGroupRecord>({
    url: '/system/notice',
    data: () => {
      return data
    },
  })
}

export function deleteSystemNotice(id: number | string[] | number[]) {
  return deleted<null>({
    url: '/system/notice',
    data: () => {
      return {
        id: id,
      }
    },
  })
}

export function getSystemNoticeTest(id: number) {
  return get<null>({
    url: 'system/notice/test',
    silentError: true,
    data: () => {
      return {
        id: id,
      }
    },
  })
}

export function getSystemNoticeName(project_product_id: number | string) {
  return get<NoticeGroupOption[]>({
    url: 'system/notice/name',
    data: () => {
      return {
        project_product_id: project_product_id,
      }
    },
  })
}
