import { computed, ref } from 'vue'
import { reportLoadError } from '@/utils/request/load-error'
import { guideConfigKey, guideKey } from '@/components/overlays/onboarding/config'
import type { GuidePage, UserConfigUpdateResponse } from '@/api/user/config-types'
import type { UserConfigItem } from '@/api/user/profile-types'
import type { Response } from '@/api/http'

interface Dependencies {
  identity: () => string
  read: () => Promise<Response<UserConfigItem[]>>
  write: (value: boolean, page?: GuidePage) => Promise<UserConfigUpdateResponse>
}
function entry(response: unknown, key = guideKey): Record<string, unknown> | null {
  if (!response || typeof response !== 'object') throw new Error('Invalid configuration response')
  const result = response as { code?: number; data?: unknown }
  if (result.code !== 200 || !Array.isArray(result.data)) throw new Error('Invalid configuration response')
  if (result.data.some(item => !item || typeof item !== 'object' || typeof item.key !== 'string')) throw new Error('Invalid configuration items')
  const matches = result.data.filter(item => item.key === key)
  if (matches.length > 1) throw new Error('Duplicate guide configuration')
  return matches[0] || null
}

export function createFirstLoginGuide(deps: Dependencies) {
  const visible = ref(false), loading = ref(false)
  const phase = ref<'steps' | 'complete'>('steps'), step = ref(0), page = ref<GuidePage>()
  let version = 0
  const initializedFor = ref(''), attempted = new Set<string>()
  const checked = computed(() => !!deps.identity() && initializedFor.value === `${deps.identity()}:${page.value || ''}`)
  const valid = (current: number, identity: string) => current === version && !!identity && deps.identity() === identity
  function reset() {
    ++version
    visible.value = loading.value = false
    phase.value = 'steps'; step.value = 0; page.value = undefined
    initializedFor.value = ''; attempted.clear()
  }
  async function initialize(snapshot?: unknown, targetPage?: GuidePage) {
    const identity = deps.identity(), checkKey = `${identity}:${targetPage || ''}`
    if (!identity || attempted.has(checkKey) || visible.value) return
    attempted.add(checkKey); initializedFor.value = checkKey; page.value = targetPage
    const current = ++version, key = guideConfigKey(targetPage)
    loading.value = true
    try {
      const response = snapshot === undefined ? await deps.read() : snapshot
      if (!valid(current, identity)) return
      const existing = entry(response, key)
      if (existing && existing.value !== false) return
      const saved = await deps.write(true, targetPage)
      if (!valid(current, identity)) return
      if (entry(saved, key)?.value !== true || !saved || typeof saved !== 'object' || !('claimed_keys' in saved) || !Array.isArray(saved.claimed_keys)) throw new Error('Invalid guide claim response')
      if (saved.claimed_keys.includes(key)) {
        phase.value = 'steps'; step.value = 0; visible.value = true
      }
    } catch (error) {
      if (valid(current, identity)) reportLoadError(error, '新手引导状态读取或保存失败，可稍后重新进入此页面')
    } finally { if (valid(current, identity)) loading.value = false }
  }
  function finish(status: 'completed' | 'dismissed') {
    if (!visible.value || phase.value === 'complete') { visible.value = false; return }
    phase.value = status === 'completed' ? 'complete' : 'steps'
    visible.value = status === 'completed'
  }
  return { visible, loading, checked, phase, page, step, initialize, finish, reset }
}
