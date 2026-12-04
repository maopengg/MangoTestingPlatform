import { post } from '@/api/http'

export type EvaluationAiProvider = 'openai_compatible' | 'openai' | 'azure_openai'

export type SystemAiTestResult =
  | { status: false; message: string }
  | { status: true; message: string; provider_type: EvaluationAiProvider; model: string; reply: string; capability?: 'vision' }

export function postSystemAiTest(capability: 'text' | 'vision' = 'text') {
  return post<SystemAiTestResult>({
    url: '/system/ai/test',
    data: () => ({ capability }),
  })
}
