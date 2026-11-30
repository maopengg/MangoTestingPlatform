import type { InterfacePreferences } from '@/utils/preferences/interface-preferences'
import type { GuideConfigKey } from '@/components/overlays/onboarding/types'

export type UserConfigUpdate = Array<
  | {
      key: 'interface'
      value: Partial<Omit<InterfacePreferences, 'actionBar'>> & {
        actionBar?: Partial<InterfacePreferences['actionBar']>
      }
    }
  | { key: 'selected_environment'; value: number | null }
  | { key: 'notification_subscriptions'; value: { version: 1; disabled: string[] } }
  | { key: GuideConfigKey; value: boolean }
>
