import { get } from '@/api/http'
import request from '@/api/axios.config'
import type { AxiosResponse } from 'axios'

export interface SkillCatalogItem {
  key: string
  name: string
  description: string
  sections: Array<{ title: string; summary: string }>
}

export interface SkillCatalogDetail extends SkillCatalogItem {
  content: string
  files: string[]
}

export function getSystemSkillList() {
  return get<SkillCatalogItem[]>({
    url: 'system/skill/list',
    data: () => ({}),
  })
}

export function getSystemSkillDetail(key: string) {
  return get<SkillCatalogDetail>({
    url: 'system/skill/detail',
    data: () => ({ key }),
  })
}

export function downloadSystemSkill(key: string): Promise<AxiosResponse<Blob>> {
  return request.get<Blob>('system/skill/download', {
    params: { key },
    responseType: 'blob',
  })
}
