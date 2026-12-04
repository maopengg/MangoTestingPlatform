<template>
  <section class="mango-personal-credential">
    <div class="mango-section-title"><h2>MCP 接入</h2></div>
    <div class="mango-personal-credential__row">
      <span>MCP APIKey</span><code>{{ apiKey ? (revealed ? apiKey : apiKey.length > 18 ? `${apiKey.slice(0, 6)}••••••••${apiKey.slice(-4)}` : '••••••••') : '点击查看或复制' }}</code>
      <a-button size="small" :loading="keyLoading" :disabled="keyLoading || copying" @click="toggleKey">{{ revealed ? '隐藏' : '显示' }}</a-button>
      <a-button type="primary" size="small" :loading="copying" :disabled="keyLoading || copying" @click="copyKey(false)">复制 Key</a-button>
      <a-button size="small" :loading="copying" :disabled="keyLoading || copying" @click="copyKey(true)">复制 Authorization</a-button>
    </div>
  </section>
</template>
<script setup lang="ts">
  import { onActivated, onBeforeUnmount, onDeactivated, ref, watch } from 'vue'
  import { Message } from '@arco-design/web-vue'
  import { getCurrentUserApiKey } from '@/api/user/user'
  import useUserStore from '@/store/modules/user'
  import { reportLoadError } from '@/utils/request/load-error'
  import { writeClipboardText } from '@/utils/clipboard'
  import { successResponse } from '../records'
  const user = useUserStore()
  const apiKey = ref(''), revealed = ref(false), keyLoading = ref(false), copying = ref(false)
  let epoch = 0, disposed = false, active = true
  const identity = () => `${user.userId}:${user.roleId}:${user.token}:${user.selected_environment}`
  async function readKey(): Promise<string> {
    if (apiKey.value) return apiKey.value
    const response = await getCurrentUserApiKey(user.token)
    successResponse(response)
    const { data } = response
    if (!data || typeof data !== 'object' || !('api_key' in data) || typeof data.api_key !== 'string' || !data.api_key) throw Error('Invalid credential response')
    return data.api_key
  }
  async function credential(copy: boolean, auth = false) {
    if (keyLoading.value || copying.value || disposed || !active) return
    const current = epoch, owner = identity()
    keyLoading.value = !copy; copying.value = copy
    try {
      const key = await readKey()
      if (disposed || current !== epoch || owner !== identity()) return
      apiKey.value = key
      if (copy) { await writeClipboardText(auth ? `Bearer ${key}` : key); if (!disposed && current === epoch) Message.success('已复制') }
      else revealed.value = !revealed.value
    } catch (error) { if (!disposed && current === epoch) reportLoadError(error, copy ? '复制失败，请重试或显示后手动复制' : 'APIKey 加载失败，请重试') }
    finally { if (!disposed && current === epoch) { keyLoading.value = false; copying.value = false } }
  }
  const toggleKey = () => credential(false)
  const copyKey = (auth: boolean) => credential(true, auth)
  function clearContext() { ++epoch; apiKey.value = ''; revealed.value = keyLoading.value = copying.value = false }
  watch(identity, clearContext, { flush: 'sync' })
  onActivated(() => { active = true })
  onDeactivated(() => { active = false; clearContext() })
  onBeforeUnmount(() => { disposed = true; clearContext() })
</script>
<style scoped>
  .mango-personal-credential { margin-top: var(--m-space-lg); padding-top: var(--m-space-lg); border-top: 1px solid var(--m-border); }
  .mango-personal-credential__row { display: flex; align-items: center; flex-wrap: wrap; gap: var(--m-page-gap); }
  .mango-personal-credential__row code { overflow-wrap: anywhere; padding: var(--m-space-xs) var(--m-space-md); border-radius: var(--m-radius-md); background: var(--m-surface-soft); color: var(--m-text-2); font-size: var(--m-font-body); }
</style>
