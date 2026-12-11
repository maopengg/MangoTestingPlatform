import type { Response } from '@/api/http'
import type { InterfacePreferences } from '@/utils/preferences/interface-preferences'
import type { UserConfigItem } from './profile-types'

export type GuidePage =
  | 'home' | 'product' | 'test_object' | 'api_coverage' | 'api_service'
  | 'api_case' | 'api_case_details' | 'ui_elements' | 'ui_steps' | 'ui_case_details'
  | 'pytest_repository' | 'pytest_binding' | 'pytest_case' | 'report' | 'tasks'
  | 'data_template' | 'perf_scenario' | 'evaluation_case'
export type GuideConfigKey = `first_login_guide_${GuidePage}`

export type UserConfigUpdate = Array<
  | {
      key: 'interface'
      value: (Partial<Omit<InterfacePreferences, 'actionBar'>> & {
        actionBar?: Partial<InterfacePreferences['actionBar']>
      }) | null
    }
  | { key: 'selected_environment'; value: number | null }
  | { key: 'notification_subscriptions'; value: { version: 1; disabled: string[] } | null }
  | { key: GuideConfigKey; value: boolean }
>

export type UserConfigUpdateResponse = Response<UserConfigItem[]> & { claimed_keys: GuideConfigKey[] }
export interface UserConfigClearResult { count: 0 | 1 }
export interface UserConfigRequestContext { token: string }
