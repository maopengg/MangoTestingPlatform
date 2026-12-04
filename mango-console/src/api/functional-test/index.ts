import { deleted, get, post, put } from '@/api/http'
import type { Response } from '@/api/http'
import type {
  FunctionalGridViewRecord, FunctionalGridViewSave, ManualCaseVersion,
  ManualCaseBatchUpdateResult,
} from './types'
import type {
  FunctionalIterationBoard,
  FunctionalIterationCreate,
  FunctionalIterationGantt,
  FunctionalIterationGanttQuery,
  FunctionalIterationQuery,
  FunctionalIterationRecord,
  FunctionalIterationSaved,
  FunctionalIterationUpdate,
} from './iteration-types'
import type {
  FunctionalContextResourceCreate,
  FunctionalContextResourceDeleteResult,
  FunctionalContextResourceQuery,
  FunctionalContextResourceRecord,
  FunctionalContextResourceUpdate,
} from './context-resource-types'
import type {
  FunctionalModuleCount, ManualSuiteContextCandidates, ManualSuiteCreate, ManualSuiteDeleteResult,
  ManualSuiteQuery, ManualSuiteRecord, ManualSuiteSaved, ManualSuiteTransition,
  ManualSuiteTransitionResult, ManualSuiteUpdate,
} from './suite-types'
import type {
  FunctionalIterationCaseRecord, FunctionalIterationCasesQuery, ManualCaseCategories,
  ManualCaseBatchCreate, ManualCaseBatchUpdate, ManualCaseCategoryQuery, ManualCaseDelete,
  ManualCaseModuleDistribution, ManualCaseQuery, ManualCaseRecord, ManualCaseSaved,
  ManualCaseAutomationBind, ManualCaseAutomationBinding, ManualCaseCreate, ManualCaseUpdate,
} from './case-types'
import type {
  FunctionalDefectCreate, FunctionalDefectQuery, FunctionalDefectRecord, FunctionalDefectRelatedQuery,
  FunctionalDefectRelationUpdate, FunctionalDefectScope, FunctionalDefectStats,
  FunctionalDefectTransition, FunctionalDefectUpdate,
} from './defect-types'
import type {
  FunctionalDefectRetestPlanCreate, FunctionalPlanCaseRecord, FunctionalPlanCaseUpdate,
  FunctionalPlanCasesAdded, FunctionalPlanCasesSelection, FunctionalPlanCreate,
  FunctionalPlanDetail, FunctionalPlanQuery, FunctionalPlanRecord, FunctionalPlanRelatedQuery,
  FunctionalPlanRequirementOption, FunctionalPlanSaved, FunctionalPlanUpdate,
} from './plan-types'
import type {
  FunctionalRequirementSaved, FunctionalRequirementTaskCreate, FunctionalRequirementTaskRecord,
  FunctionalRequirementTaskUpdate, FunctionalRequirementUpdate,
} from './requirement-types'

export function getFunctionalIterations(data: FunctionalIterationQuery) {
  return get<FunctionalIterationRecord[]>({ url: '/functional-test/iteration', data: () => data })
}

export function getFunctionalIterationDetail(id: number | string) {
  return get<FunctionalIterationRecord>({ url: '/functional-test/iteration/detail', data: () => ({ id }) })
}

export function getFunctionalIterationGantt(data: FunctionalIterationGanttQuery) {
  return get<FunctionalIterationGantt>({ url: '/functional-test/iteration/gantt', data: () => data })
}

export function getFunctionalIterationBoard(iterationId: number | string) {
  return get<FunctionalIterationBoard>({ url: '/functional-test/iteration/board', data: () => ({ iteration_id: iterationId }) })
}

export function getFunctionalIterationCases(data: FunctionalIterationCasesQuery) {
  return get<FunctionalIterationCaseRecord[]>({ url: '/functional-test/iteration/cases', data: () => data })
}

export function postFunctionalIteration(data: FunctionalIterationCreate) {
  return post<FunctionalIterationSaved>({ url: '/functional-test/iteration', data: () => data })
}

export function putFunctionalIteration(data: FunctionalIterationUpdate) {
  return put<FunctionalIterationSaved>({ url: '/functional-test/iteration', data: () => data })
}

export function deleteFunctionalIteration(id: number) {
  return deleted<null>({ url: '/functional-test/iteration', data: () => ({ id }) })
}

export function getManualSuite(data: ManualSuiteQuery) {
  return get<ManualSuiteRecord[]>({ url: '/functional-test/suite', data: () => data })
}

export function putFunctionalRequirement(data: FunctionalRequirementUpdate) {
  return put<FunctionalRequirementSaved>({ url: '/functional-test/requirement', data: () => data })
}

export function postManualSuite(data: ManualSuiteCreate) {
  return post<ManualSuiteSaved>({ url: '/functional-test/suite', data: () => data })
}

export function putManualSuite(data: ManualSuiteUpdate) {
  return put<ManualSuiteSaved>({ url: '/functional-test/suite', data: () => data })
}

export function deleteManualSuite(id: number) {
  return deleted<ManualSuiteDeleteResult>({ url: '/functional-test/suite', data: () => ({ id }) })
}

export function confirmManualSuiteSubmit(id: number | string) {
  return post<ManualSuiteRecord>({ url: '/functional-test/suite/confirm-submit', data: () => ({ id }) })
}

export function transitionManualSuiteStatus(data: ManualSuiteTransition) {
  return post<ManualSuiteTransitionResult>({ url: '/functional-test/suite/status', data: () => data })
}

export function unlinkManualSuiteCases(data: { suite_id: number | string; case_ids: Array<number | string> }) {
  return deleted<{ unlinked_case_ids: number[] }>({ url: '/functional-test/suite/cases', data: () => data })
}

export function getFunctionalRequirementTasks(requirementVersion: number) {
  return get<FunctionalRequirementTaskRecord[]>({ url: '/functional-test/requirement-task', data: () => ({ requirement_version: requirementVersion }) })
}

export function postFunctionalRequirementTask(data: FunctionalRequirementTaskCreate) {
  return post<FunctionalRequirementTaskRecord>({ url: '/functional-test/requirement-task', data: () => data })
}

export function putFunctionalRequirementTask(data: FunctionalRequirementTaskUpdate) {
  return put<FunctionalRequirementTaskRecord>({ url: '/functional-test/requirement-task', data: () => data })
}

export function deleteFunctionalRequirementTask(id: number) {
  return deleted<null>({ url: '/functional-test/requirement-task', data: () => ({ id }) })
}

export function getFunctionalRequirementCases(requirementVersion: number) {
  return get<ManualCaseRecord[]>({ url: '/functional-test/requirement-case', data: () => ({ requirement_version: requirementVersion }) })
}

export function bindFunctionalRequirementCases(requirementVersion: number, caseIds: number[]) {
  return post<{ bound_count: number }>({
    url: '/functional-test/requirement-case/bind',
    data: () => ({ requirement_version: requirementVersion, case_ids: caseIds }),
  })
}

export function unbindFunctionalRequirementCases(requirementVersion: number, caseIds: number[]) {
  return deleted<{ unbound_count: number }>({
    url: '/functional-test/requirement-case/unbind',
    data: () => ({ requirement_version: requirementVersion, case_ids: caseIds }),
  })
}

export function getManualCase(data: ManualCaseQuery) {
  return get<ManualCaseRecord[]>({ url: '/functional-test/case', data: () => data })
}

export function getManualCaseExport(data: ManualCaseQuery) {
  return get<ManualCaseRecord[]>({ url: '/functional-test/case/export', data: () => data })
}

export function getManualCaseModules(data: { project_product_id?: number | string }) {
  return get<ManualCaseModuleDistribution>({ url: '/functional-test/case/modules', data: () => data })
}

export function getManualSuiteModuleCounts(projectProduct: number | string) {
  return get<FunctionalModuleCount[]>({
    url: '/functional-test/suite/module-counts',
    data: () => ({ project_product: projectProduct }),
  })
}

export function getManualCaseModuleCounts(projectProduct: number | string) {
  return get<FunctionalModuleCount[]>({
    url: '/functional-test/case/module-counts',
    data: () => ({ project_product: projectProduct }),
  })
}

export function getManualSuiteContextCandidates(suiteId: number | string) {
  return get<ManualSuiteContextCandidates>({
    url: '/functional-test/suite/context-candidates',
    data: () => ({ suite_id: suiteId }),
  })
}

export function postManualCase(data: ManualCaseCreate) {
  return post<ManualCaseSaved>({ url: '/functional-test/case', data: () => data })
}

export function postManualCaseBatch(data: ManualCaseBatchCreate) {
  return post<ManualCaseRecord[]>({ url: '/functional-test/case/batch-create', data: () => data, silentError: true })
}

export function putManualCase(data: ManualCaseUpdate) {
  return put<ManualCaseSaved>({ url: '/functional-test/case', data: () => data })
}

export function putManualCaseBatch(data: ManualCaseBatchUpdate): Promise<Response<ManualCaseBatchUpdateResult>> {
  return put<ManualCaseBatchUpdateResult>({ url: '/functional-test/case/batch-update', data: () => data, silentError: true })
}

export function deleteManualCase(data: ManualCaseDelete) {
  return deleted<{ count: number }>({
    url: '/functional-test/case',
    data: () => {
      if (typeof data === 'number' || Array.isArray(data)) {
        return { id: data }
      }
      if ('ids' in data && Array.isArray(data.ids)) {
        return { ...data, id: data.ids }
      }
      return data
    },
  })
}

export function getManualCaseDetail(id: number) {
  return get<ManualCaseRecord>({ url: '/functional-test/case/detail', data: () => ({ id }) })
}

export function getManualCaseVersions(id: number) {
  return get<ManualCaseVersion[]>({ url: '/functional-test/case/versions', data: () => ({ id }) })
}

export function getFunctionalContextResource(data: FunctionalContextResourceQuery) {
  return get<FunctionalContextResourceRecord[]>({ url: '/functional-test/context-resource', data: () => data })
}

export function postFunctionalContextResource(data: FunctionalContextResourceCreate) {
  return post<FunctionalContextResourceRecord>({ url: '/functional-test/context-resource', data: () => data })
}

export function putFunctionalContextResource(data: FunctionalContextResourceUpdate) {
  return put<FunctionalContextResourceRecord>({ url: '/functional-test/context-resource', data: () => data })
}

export function deleteFunctionalContextResource(id: number) {
  return deleted<FunctionalContextResourceDeleteResult>({ url: '/functional-test/context-resource', data: () => ({ id }) })
}

export function postManualAutomationBind(data: ManualCaseAutomationBind) {
  return post<ManualCaseAutomationBinding>({ url: '/functional-test/case/automation/bind', data: () => data })
}

export function getFunctionalCaseCategoryOptions(data: ManualCaseCategoryQuery) {
  return get<ManualCaseCategories>({ url: '/functional-test/case/category-options', data: () => data })
}

export function getFunctionalRequirements(data: Pick<FunctionalPlanQuery, 'project_product' | 'page' | 'pageSize'>) {
  return get<FunctionalPlanRequirementOption[]>({ url: '/functional-test/plan/requirement-options', data: () => data })
}

export function getFunctionalPlans(data: FunctionalPlanQuery) {
  return get<FunctionalPlanRecord[]>({ url: '/functional-test/plan', data: () => data })
}

export function postFunctionalPlan(data: FunctionalPlanCreate) {
  return post<FunctionalPlanSaved>({ url: '/functional-test/plan', data: () => data })
}

export function putFunctionalPlan(data: FunctionalPlanUpdate) {
  return put<FunctionalPlanSaved>({ url: '/functional-test/plan', data: () => data })
}

export function deleteFunctionalPlan(id: number) {
  return deleted<null>({ url: '/functional-test/plan', data: () => ({ id }) })
}

export function getFunctionalPlanDetail(id: number | string) {
  return get<FunctionalPlanDetail>({ url: '/functional-test/plan/detail', data: () => ({ id }) })
}

export function getRelatedFunctionalPlans(data: FunctionalPlanRelatedQuery) {
  return get<FunctionalPlanRecord[]>({ url: '/functional-test/plan/related', data: () => data })
}

export function getFunctionalPlanCases(planId: number | string) {
  return get<FunctionalPlanCaseRecord[]>({ url: '/functional-test/plan/cases', data: () => ({ plan_id: planId }) })
}

export function addFunctionalPlanCases(data: { plan_id: number | string; case_ids: Array<number | string> }) {
  return post<FunctionalPlanCasesAdded>({ url: '/functional-test/plan/case/add', data: () => data })
}

export function removeFunctionalPlanCases(data: FunctionalPlanCasesSelection) {
  return deleted<{ count: number }>({ url: '/functional-test/plan/case/remove', data: () => data })
}

export function putFunctionalPlanCase(data: FunctionalPlanCaseUpdate) {
  return put<FunctionalPlanCaseRecord>({ url: '/functional-test/plan/case', data: () => data })
}

export function copyFunctionalPlanCases(data: { plan_id: number | string; source_plan_id: number | string }) {
  return post<FunctionalPlanCasesAdded>({ url: '/functional-test/plan/case/copy', data: () => data })
}

export function startFunctionalPlan(planId: number | string, updateRequirementStatus = false) {
  return post<FunctionalPlanSaved>({
    url: '/functional-test/plan/start',
    data: () => ({ plan_id: planId, update_requirement_status: updateRequirementStatus }),
  })
}

export function finishFunctionalPlan(planId: number | string) {
  return post<FunctionalPlanSaved>({ url: '/functional-test/plan/finish', data: () => ({ plan_id: planId }) })
}

export function batchFunctionalPlanResult(data: FunctionalPlanCasesSelection & { result: number }) {
  return post<FunctionalPlanCaseRecord[]>({ url: '/functional-test/plan/case/batch-result', data: () => data })
}

export function getFunctionalGridView(gridKey: FunctionalGridViewSave['grid_key']) {
  return get<FunctionalGridViewRecord[]>({ url: '/functional-test/case/grid-view', data: () => ({ grid_key: gridKey }) })
}

export function saveFunctionalGridView(data: FunctionalGridViewSave) {
  return post<FunctionalGridViewRecord>({ url: '/functional-test/case/grid-view', data: () => data })
}

export function getFunctionalDefects(data: FunctionalDefectQuery) {
  return get<FunctionalDefectRecord[]>({ url: '/functional-test/defect', data: () => data })
}

export function getFunctionalDefectDetail(id: number | string) {
  return get<FunctionalDefectRecord>({ url: '/functional-test/defect/detail', data: () => ({ id }) })
}

export function postFunctionalDefect(data: FunctionalDefectCreate) {
  return post<FunctionalDefectRecord>({ url: '/functional-test/defect', data: () => data })
}

export function putFunctionalDefect(data: FunctionalDefectUpdate) {
  return put<FunctionalDefectRecord>({ url: '/functional-test/defect', data: () => data })
}

export function deleteFunctionalDefect(id: number) {
  return deleted<null>({ url: '/functional-test/defect', data: () => ({ id }) })
}

export function transitionFunctionalDefect(data: FunctionalDefectTransition) {
  return post<FunctionalDefectRecord>({ url: '/functional-test/defect/status', data: () => data })
}

export function getFunctionalDefectStats(data: FunctionalDefectScope) {
  return get<FunctionalDefectStats>({ url: '/functional-test/defect/stats', data: () => data })
}

export function getRelatedFunctionalDefects(data: FunctionalDefectRelatedQuery) {
  return get<FunctionalDefectRecord[]>({ url: '/functional-test/defect/related', data: () => data })
}

export function getFunctionalDefectOptions(data: { project_product?: number | string; keyword?: string }) {
  return get<Array<Pick<FunctionalDefectRecord, 'id' | 'defect_no' | 'title' | 'status'>>>({
    url: '/functional-test/defect/options', data: () => data,
  })
}

export function bindFunctionalDefectCases(data: FunctionalDefectRelationUpdate) {
  return post<{ created_count: number }>({ url: '/functional-test/defect/case/bind', data: () => data })
}

export function unbindFunctionalDefectCases(data: FunctionalDefectRelationUpdate & { relation_ids?: Array<number | string> }) {
  return deleted<{ deleted_count: number }>({ url: '/functional-test/defect/case/unbind', data: () => data })
}

export function createFunctionalDefectRetestPlan(data: FunctionalDefectRetestPlanCreate) {
  return post<FunctionalPlanRecord>({ url: '/functional-test/defect/retest-plan', data: () => data })
}
