import { getApiCaseVersions, getApiCaseVersionDetail, freezeApiCaseDraft } from '../../../src/api/apitest/case-version'
import type { ApiCaseRelease, ApiCaseVersionDetail } from '../../../src/types/apitest/case-version'
import { getApiInfoVersionList, getApiInfoVersionDetail, createApiInfoVersion, publishApiInfoVersion } from '../../../src/api/apitest/info-version'
import type { ApiInfoVersionRow, ApiInfoVersionDetail } from '../../../src/api/apitest/info-version-types'

// 仅替代网络传输边界；业务 API 模块和返回类型使用真实源码。
export interface Response<T = unknown> { data: T; code: number; msg: string; totalSize: number }
interface HttpOption { url: string; data?: () => unknown; losslessJson?: boolean }
export declare function get<T>(options: HttpOption): Promise<Response<T>>
export declare function post<T>(options: HttpOption): Promise<Response<T>>
export declare function deleted<T>(options: HttpOption): Promise<Response<T>>

type IsAny<T> = 0 extends 1 & T ? true : false
type AssertFalse<T extends false> = T
type Equal<T, U> = (<V>() => V extends T ? 1 : 2) extends (<V>() => V extends U ? 1 : 2) ? true : false
type AssertTrue<T extends true> = T
type ListData = Awaited<ReturnType<typeof getApiCaseVersions>>['data']
type DetailData = Awaited<ReturnType<typeof getApiCaseVersionDetail>>['data']
type FreezeData = Awaited<ReturnType<typeof freezeApiCaseDraft>>['data']
type ListIsTyped = AssertFalse<IsAny<ListData>>
type DetailIsTyped = AssertFalse<IsAny<DetailData>>
type ListUsesRelease = AssertTrue<Equal<ListData, ApiCaseRelease[]>>
type DetailUsesRelationalConfiguration = AssertTrue<Equal<DetailData, ApiCaseVersionDetail>>
type FreezeReturnsSameVersionIdentity = AssertTrue<Equal<FreezeData, ApiCaseRelease>>
type InfoList = AssertTrue<Equal<Awaited<ReturnType<typeof getApiInfoVersionList>>['data'], ApiInfoVersionRow[]>>
type InfoDetail = AssertTrue<Equal<Awaited<ReturnType<typeof getApiInfoVersionDetail>>['data'], ApiInfoVersionDetail>>
type InfoFreeze = AssertTrue<Equal<Awaited<ReturnType<typeof createApiInfoVersion>>['data'], ApiInfoVersionRow>>
type InfoPublish = AssertTrue<Equal<Awaited<ReturnType<typeof publishApiInfoVersion>>['data'], ApiInfoVersionRow>>
