<template>
  <router-view />
  <PinnedBackgroundTasks v-if="taskPanel.isPinned" :key="taskPanel.owner" />
</template>

<script setup lang="ts">
  import { onBeforeUnmount, onMounted, watch, watchEffect } from 'vue'
  import { useRoute } from 'vue-router'
  import PinnedBackgroundTasks from '@/components/feedback/PinnedBackgroundTasks.vue'
  import { useBackgroundTaskPanel } from '@/store/modules/background-task-panel'
  import usePlatformBrandingStore from '@/store/modules/platform-branding'
  import useUserStore from '@/store/modules/user'
  import useUserPreferencesStore from '@/store/modules/user-preferences'

  const stopPreferences = useUserPreferencesStore().start()
  onBeforeUnmount(stopPreferences)
  const branding = usePlatformBrandingStore()
  const user = useUserStore()
  const taskPanel = useBackgroundTaskPanel()
  watch(
    () => user.token && user.userId > 0 ? `${user.userId}:${user.roleId}` : '',
    owner => taskPanel.setOwner(owner),
    { immediate: true, flush: 'sync' }
  )
  const route = useRoute()
  watchEffect(() => {
    const pageTitle = typeof route.meta.title === 'string' ? route.meta.title : ''
    document.title = pageTitle ? `${branding.projectName} | ${pageTitle}` : branding.projectName
  })
  onMounted(() => { void branding.loadPublicConfig().catch(() => {}) })
</script>
