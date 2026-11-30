<template>
  <section class="mango-notification-subscriptions" :aria-busy="loading">
    <div class="mango-notification-subscriptions__header">
      <h2 class="mango-section-heading">通知订阅</h2>
      <a-space wrap>
        <a-button v-if="failed" size="small" :loading="loading" @click="load">重新加载</a-button>
        <a-button size="small" :loading="savingKey === '*'" :disabled="loading || failed || !!savingKey || !hasDisabled" @click="restore">
          恢复全部订阅
        </a-button>
      </a-space>
    </div>
    <p class="mango-notification-subscriptions__hint">默认全部订阅。关闭后不再弹出该类主动通知，也不新增铃铛消息；不影响任务执行、结果保存和页面状态同步。</p>
    <a-table :columns="notificationSubscriptionColumns" :data="items" :loading="loading"
      :pagination="false" :scroll="{ x: notificationSubscriptionScrollX }" row-key="key">
      <template #subscription="{ record }">
          <a-switch v-if="record.configurable" :model-value="record.enabled" :aria-label="record.name"
            :loading="savingKey === record.key" :disabled="!!savingKey || loading || failed"
            :before-change="() => toggle(record)" />
          <a-tag v-else>始终接收</a-tag>
      </template>
      <template #empty><div v-if="!loading && !failed" class="mango-empty-state">暂无通知订阅项</div></template>
    </a-table>
  </section>
</template>

<script setup lang="ts">
  import { computed, onActivated, onBeforeUnmount, onDeactivated, onMounted, ref, watch } from 'vue'
  import { useRoute } from 'vue-router'
  import { Message } from '@arco-design/web-vue'
  import useUserStore from '@/store/modules/user'
  import { getNotificationSubscriptions } from '@/api/user/notification-subscriptions'
  import { updateUserConfig } from '@/api/user/user'
  import { reportLoadError } from '@/utils/request/load-error'
  import { successResponse } from '../records'
  import { readNotificationSubscriptions, subscriptionDisabledKeys } from '../notification-subscriptions'
  import type { NotificationSubscription } from '../notification-subscriptions'
  import { notificationSubscriptionColumns, notificationSubscriptionScrollX } from '../config'

  const user = useUserStore(), route = useRoute()
  const items = ref<NotificationSubscription[]>([])
  const loading = ref(false), failed = ref(false), savingKey = ref('')
  const hasDisabled = computed(() => items.value.some(item => item.configurable && !item.enabled))
  let active = true, disposed = false, epoch = 0, readVersion = 0
  const identity = () => [user.userId, user.roleId, user.token, user.selected_environment].join(':')
  const available = () => active && !disposed && !!user.token && user.userId > 0 && route.path === '/personal/info'
  function invalidate(): void {
    epoch++; readVersion++; items.value = []; loading.value = false; failed.value = false; savingKey.value = ''
  }
  async function load(): Promise<void> {
    if (!available() || loading.value || savingKey.value) return
    const version = epoch, request = ++readVersion, token = user.token
    const current = () => available() && epoch === version && request === readVersion && token === user.token
    loading.value = true; failed.value = false
    try {
      const response = await getNotificationSubscriptions(token)
      if (current()) items.value = readNotificationSubscriptions(response)
    } catch (error) {
      if (current()) { failed.value = true; reportLoadError(error, '通知订阅加载失败，请重试') }
    } finally { if (current()) loading.value = false }
  }
  async function save(disabled: string[], key: string): Promise<boolean> {
    if (!available() || loading.value || failed.value || savingKey.value) return false
    const version = epoch, token = user.token
    const current = () => available() && epoch === version && token === user.token
    savingKey.value = key
    try {
      const response = await updateUserConfig([{ key: 'notification_subscriptions', value: { version: 1, disabled } }], { token })
      if (!current()) return false
      successResponse(response)
      items.value = items.value.map(item => ({ ...item, enabled: !item.configurable || !disabled.includes(item.key) }))
      Message.success(key === '*' ? '已恢复全部订阅' : '通知订阅已更新')
      // 开关为受控值，始终以已确认的服务端保存结果渲染，不由组件再次反转。
      return false
    } catch (error) {
      if (current()) reportLoadError(error, '通知订阅保存失败，请重试')
      return false
    } finally { if (current()) savingKey.value = '' }
  }
  function toggle(item: NotificationSubscription): Promise<boolean> {
    if (!items.value.includes(item) || !item.configurable) return Promise.resolve(false)
    return save(subscriptionDisabledKeys(items.value, item.key, !item.enabled), item.key)
  }
  async function restore(): Promise<void> { if (hasDisabled.value) await save([], '*') }
  watch(identity, () => { invalidate(); void load() }, { flush: 'sync' })
  watch(() => route.path, () => { invalidate(); void load() }, { flush: 'sync' })
  onMounted(load)
  onActivated(() => { active = true; if (!items.value.length) void load() })
  onDeactivated(() => { active = false; invalidate() })
  onBeforeUnmount(() => { disposed = true; invalidate() })
</script>

<style scoped>
  .mango-notification-subscriptions { flex: 1; min-width: 0; padding: var(--m-card-padding); }
  .mango-notification-subscriptions__header { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: var(--m-page-gap); }
  .mango-notification-subscriptions__hint { color: var(--m-muted); font-size: var(--m-font-caption); line-height: 1.6; }
</style>
