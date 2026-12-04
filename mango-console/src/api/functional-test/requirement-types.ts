import type { UserReference } from '@/api/user/profile-types'

export interface FunctionalRequirementSaved {
  id: number
  requirement_key: string
  name: string
  project_product: number
  owner: number
  update_user: number | null
  status: number
  issue_type: number
  requirement_category: number
  create_time: string
  update_time: string
}

export type FunctionalRequirementUpdate = Partial<Omit<FunctionalRequirementSaved,
  'id' | 'owner' | 'update_user' | 'create_time' | 'update_time'>> & { id: number; owner?: number | null }

export interface FunctionalRequirementTaskCreate {
  requirement_version: number
  name: string
  task_type?: number
  status?: number
  owner?: number | null
  planned_start_date?: string | null
  planned_end_date?: string | null
  actual_start_at?: string | null
  actual_end_at?: string | null
  estimated_person_days?: string | number | null
  actual_person_days?: string | number | null
  self_test_status?: number
  sort_order?: number
  remark?: string | null
}

export type FunctionalRequirementTaskUpdate = Partial<FunctionalRequirementTaskCreate> & { id: number }

export interface FunctionalRequirementTaskRecord extends Required<Omit<FunctionalRequirementTaskCreate,
  'owner' | 'estimated_person_days' | 'actual_person_days'>> {
  id: number
  owner: UserReference | null
  update_user: UserReference | null
  estimated_person_days: string | null
  actual_person_days: string | null
  create_time: string
  update_time: string
}
