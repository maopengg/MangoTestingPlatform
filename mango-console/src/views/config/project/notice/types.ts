import type { NoticeGroupListRecord } from '@/api/system/resources/notice-group'

export interface NoticeRecord extends Omit<NoticeGroupListRecord, 'mail'> {
  mail?: string[] | string | null
}
export interface NoticeDraft {
  name: string
  mail: string[]
  work_weixin: string
  feishu: string
  dingding: string
}
export interface NoticeEditorHandle {
  open(record?: NoticeRecord): void
  close(): void
}
export interface NoticeProjectContext {
  id: number | null
  name: string
}
