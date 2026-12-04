import { get, post } from '@/api/http'
import type {
  HomeActivity, HomeCaseCount, HomePageQuery, HomeReportTotals, HomeStatistics, HomeWeeklyTotals,
  ProjectQualityItem, WorkbenchTodoPage, WorkbenchTodoQuery, WorkbenchTodoRecord,
} from './home-types'

export function getSystemWorkbenchTodos(data: WorkbenchTodoQuery) {
  return get<WorkbenchTodoPage>({
    url: 'system/index/todos',
    data: () => data,
  })
}

export function postSystemWorkbenchTodoHandled(data: { id: number; handle_note?: string }) {
  return post<WorkbenchTodoRecord>({
    url: 'system/index/todos/handled',
    data,
  })
}

export function getSystemActivityLevel(params?: HomePageQuery) {
  return get<HomeActivity>({
    url: 'system/index/activity/level',
    data: () => {
      return params || {}
    },
  })
}

export function getSystemIndexStatistics() {
  return get<HomeStatistics>({
    url: 'system/index/statistics',
    data: () => {
      return {}
    },
  })
}

export function getSystemCaseResultWeekSum() {
  return get<HomeWeeklyTotals>({
    url: 'system/index/result/week/sum',
    data: () => {
      return {}
    },
  })
}

export function getSystemCaseRunSum() {
  return get<HomeReportTotals>({
    url: 'system/index/run/sum',
    data: () => {
      return {}
    },
  })
}

export function getSystemCaseSum() {
  return get<HomeCaseCount[]>({
    url: 'system/index/sum',
    data: () => {
      return {}
    },
  })
}

export function getSystemProjectQuality() {
  return get<ProjectQualityItem[]>({
    url: 'system/index/project/quality',
    data: () => {
      return {}
    },
  })
}
