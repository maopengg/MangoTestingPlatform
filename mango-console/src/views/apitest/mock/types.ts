export type MockEntityId = number | string
export interface MockFilters {
  project_product: MockEntityId | MockEntityId[] | null
  id: string
  name: string
  mock_key: string
  method: number[]
  enabled: number[]
  record_call_log: number[]
}
export interface MockStatePatch {
  enabled?: boolean
  record_call_log?: boolean
}
