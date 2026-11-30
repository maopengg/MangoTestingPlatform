export type GuidePage = 'home' | 'ui_page' | 'ui_elements' | 'ui_steps' | 'ui_case' | 'ui_case_details' | 'api_case' | 'api_case_details' | 'report' | 'tasks'
export type GuideConfigKey = `first_login_guide_${GuidePage}`
export interface GuideStep {
  title: string
  description: string
  targets: string[]
  path?: string
  action?: string
}
