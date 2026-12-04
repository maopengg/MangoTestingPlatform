import type { EvaluationGraderQuery } from '@/api/evaluation/shared-types'
import type { GraderFilters } from './types'

export function createGraderFilters(): GraderFilters {
  return { search: '', categories: [] }
}

export function graderQuery(filters: GraderFilters): EvaluationGraderQuery {
  const query: EvaluationGraderQuery = {}
  if (filters.search) query.search = filters.search
  if (filters.categories.length) query.category__in = filters.categories.join(',')
  return query
}
