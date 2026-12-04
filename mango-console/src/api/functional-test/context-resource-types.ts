export interface FunctionalContextResourceQuery {
  id?: number | string
  suite?: number | string
  context_key?: number
  content_type?: number
  url_type?: number
  parse_status?: number
  enabled?: boolean
  page?: number
  pageSize?: number
}

export interface FunctionalContextResourceCreate {
  suite: number | string
  context_key: number
  title: string
  content_type?: number
  url_type?: number
  content?: string | null
  extracted_text?: string | null
  enabled?: boolean
  file?: number | string | null
  file_name?: string | null
  file_path?: string | null
  mime_type?: string | null
  file_size?: number | null
  parse_status?: number
  parse_error?: string | null
}

export type FunctionalContextResourceUpdate = Partial<FunctionalContextResourceCreate> & {
  id: number | string
}

export interface FunctionalContextResourceRecord extends Required<FunctionalContextResourceCreate> {
  id: number
  suite: number
  file: number | null
  create_user: number | null
  update_user: number | null
  create_time: string
  update_time: string
}

export interface FunctionalContextResourceDeleteResult {
  deleted_resource_ids: number[]
  deleted_count: number
  suite_ids: number[]
}
