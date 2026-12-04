<template>
  <section class="mango-personal-access">
    <div class="mango-personal-access__heading">
      <h2 class="mango-section-heading">项目与角色权限</h2>
    </div>
    <MangoPanelSpin :loading="loading" class="mango-personal-access__loading">
      <template v-if="access">
        <div class="mango-personal-access__tags">
          <a-tag :color="enumStore.colors[access.is_super_admin ? 1 : 0]">{{ access.is_super_admin ? '超级管理员' : access.role_name }}</a-tag>
          <a-tag :color="enumStore.colors[2]">{{ access.unrestricted_projects ? '全部项目/产品' : '部门授权范围' }}</a-tag>
        </div>
        <p v-if="access.role_description" class="mango-personal-access__hint">{{ access.role_description }}</p>
        <div class="mango-personal-access__trees">
          <div class="mango-personal-access__tree">
            <h3>可见项目 / 产品（{{ access.product_count }} 个产品）</h3>
            <a-tree v-if="access.project_tree.length" :data="access.project_tree" :selectable="false" default-expand-all show-line>
              <template #title="node"><span class="mango-personal-access__tree-label" :title="node.title">{{ node.title }}</span></template>
            </a-tree>
            <span v-else class="mango-personal-access__hint">暂无可见项目/产品</span>
          </div>
          <div class="mango-personal-access__tree">
            <h3>可见菜单（{{ access.menu_count }} 个页面）</h3>
            <a-tree v-if="access.menu_tree.length" :data="access.menu_tree" :selectable="false" default-expand-all show-line>
              <template #title="node"><span class="mango-personal-access__tree-label" :title="node.title">{{ node.title }}</span></template>
            </a-tree>
            <span v-else class="mango-personal-access__hint">暂无可见菜单</span>
          </div>
        </div>
      </template>
    </MangoPanelSpin>
  </section>
</template>

<script setup lang="ts">
  import { onActivated, onBeforeUnmount, onDeactivated, onMounted, ref, watch } from 'vue'
  import { getCurrentUserAccess } from '@/api/user/user'
  import useUserStore from '@/store/modules/user'
  import { useEnum } from '@/store/modules/get-enum'
  import { reportLoadError } from '@/utils/request/load-error'
  import MangoPanelSpin from '@/components/feedback/MangoPanelSpin.vue'
  import { readPersonalAccess } from '../records'
  import type { PersonalAccess } from '@/api/user/profile-types'

  const user = useUserStore(), enumStore = useEnum()
  const access = ref<PersonalAccess | null>(null), loading = ref(false)
  let epoch = 0, request = 0, disposed = false, active = true
  const identity = () => `${user.userId}:${user.roleId}:${user.token}:${user.selected_environment}`
  async function load() {
    if (disposed || !active) return
    const currentEpoch = epoch, currentRequest = ++request, owner = identity()
    loading.value = true
    try {
      const response = await getCurrentUserAccess(user.token)
      if (!disposed && currentEpoch === epoch && currentRequest === request && owner === identity()) access.value = readPersonalAccess(response)
    } catch (error) { if (!disposed && currentEpoch === epoch && currentRequest === request) reportLoadError(error, '个人权限加载失败，请重试') }
    finally { if (!disposed && currentEpoch === epoch && currentRequest === request) loading.value = false }
  }
  function clearContext() {
    ++epoch; access.value = null; loading.value = false
  }
  watch(identity, () => { clearContext(); void load() }, { flush: 'sync' })
  onMounted(load)
  onActivated(() => { active = true; if (!access.value && !loading.value) void load() })
  onDeactivated(() => { active = false; clearContext() })
  onBeforeUnmount(() => { disposed = true; clearContext() })
</script>

<style scoped>
  .mango-personal-access { flex: 1; min-width: 0; padding: var(--m-card-padding); }
  .mango-personal-access__heading, .mango-personal-access__tags { display: flex; align-items: center; flex-wrap: wrap; gap: var(--m-page-gap); }
  .mango-personal-access__heading { justify-content: space-between; }
  .mango-personal-access h3 { margin: var(--m-space-lg) 0 var(--m-page-gap); font-size: var(--m-font-body); font-weight: 600; color: var(--m-text-2); }
  .mango-personal-access__trees { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--m-page-gap); }
  .mango-personal-access__loading { display: block; width: 100%; }
  .mango-personal-access__tree { min-width: 0; }
  .mango-personal-access__tree :deep(.arco-tree-node-icon) { color: var(--m-layout-sidebar-active-text); }
  .mango-personal-access__tree-label { display: inline-block; max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; vertical-align: middle; color: var(--m-text-2); }
  .mango-personal-access__hint { color: var(--m-muted); font-size: var(--m-font-caption); }
</style>
