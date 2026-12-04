import type {
  HomeActivityDay, HomeReportCounts, HomeStatistics, WorkbenchTodoRecord,
} from '@/api/system/home-types'
import type { UpcomingScheduledTask } from '@/api/system/scheduling/task-types'
import type { SkillCatalogItem } from '@/api/system/skills/skill'

export interface HomeReportSummary {
  counts: HomeReportCounts
  passRate: number | null
}

export interface HomeActivityRow { id: string; name: string; count: number }
export interface HomeActivitySnapshot {
  rows: HomeActivityRow[]
  total: number
  activeUsers: number
  activityRate: number
  visitCount: number
  daily: HomeActivityDay[]
}

export interface UpcomingTaskRecord extends Omit<UpcomingScheduledTask, 'execution_scope' | 'project_product' | 'case_people'> {
  execution_scope: string | null
  project_product: { name: string; project: { name: string } }
  case_people: { id: number | null; name: string }
}

export interface RiskTodoItem extends Pick<WorkbenchTodoRecord,
  'id' | 'source_type' | 'source_id' | 'event_type' | 'event_type_name' | 'severity' |
  'title' | 'summary' | 'due_at' | 'occurred_at' | 'module' | 'owners' | 'can_mark_handled'> {
  project_product: UpcomingTaskRecord['project_product']
  details: Record<string, unknown>
}

export interface RiskCleanupDetail {
  item_id: string | number | null
  alias: string
  table_name: string
  environment_name: string
  database_name: string
  error: string
  primary_key: string
  primary_value: unknown
}

export type StatisticsData = {
  [Group in keyof HomeStatistics]: { [Metric in keyof HomeStatistics[Group]]: number | null }
}

export interface SkillRecord extends Omit<SkillCatalogItem, 'sections'> {
  category?: string
  original_description?: string
  has_custom_introduction?: boolean
  sections?: SkillCatalogItem['sections']
  content?: string
}

export interface SkillIntroduction {
  title?: string
  description?: string
  category?: string
}

