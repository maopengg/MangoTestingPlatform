export interface ApiInfoVersionRow {
  id: number
  api_info: number
  version_no: number | null
  version_label: string
  status: 'draft' | 'frozen' | 'published' | 'deprecated'
  parent_version: number | null
  create_time: string
  created_by_name?: string | null
  updated_by_name?: string | null
  published_by: number | null
  published_by_name: string | null
  published_at: string | null
}

export interface ApiInfoVersionDetail extends ApiInfoVersionRow {
  configuration: Record<string, unknown>
}

export type ApiInfoRelease = ApiInfoVersionRow
