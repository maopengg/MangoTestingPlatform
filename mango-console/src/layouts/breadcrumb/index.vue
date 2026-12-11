<template>
  <a-breadcrumb class="mango-breadcrumb">
    <a-breadcrumb-item v-for="(item, index) of breadcrumbs" :key="item.key">
      <button
        v-if="item.path && index < breadcrumbs.length - 1"
        class="mango-breadcrumb-link"
        type="button"
        :title="item.label"
        @click="handleSelect(item.path)"
      >
        {{ item.label }}
      </button>
      <span v-else class="mango-breadcrumb-text" :title="item.label">{{ item.label }}</span>
    </a-breadcrumb-item>
  </a-breadcrumb>
</template>

<script lang="ts">
  import { computed, defineComponent } from 'vue'
  import { useRoute, useRouter } from 'vue-router'
  import { transfromMenu } from '@/store/modules/help'
  import usePermissionStore from '@/store/modules/permission'
  import type { MenuOption } from '@/store/types'
  import { useMenuRouteTarget } from '../route-view-state'

  interface BreadcrumbItem {
    label: string
    key: string
    path?: string
  }

  function findMenuTrail(menus: MenuOption[], path: string): BreadcrumbItem[] {
    for (const menu of menus) {
      if (!menu.key || !menu.label) continue
      const item = { key: menu.key, label: menu.label }
      if (menu.key === path) {
        return [{ ...item, path: menu.children ? undefined : menu.key }]
      }
      if (menu.children) {
        const trail = findMenuTrail(menu.children, path)
        if (trail.length) return [item, ...trail]
      }
    }
    return []
  }

  export default defineComponent({
    name: 'Breadcrumb',
    setup() {
      const route = useRoute()
      const router = useRouter()
      const permissionStore = usePermissionStore()
      const menuTarget = useMenuRouteTarget()
      const menus = computed(() => transfromMenu(permissionStore.getPermissionSideBar))

      const breadcrumbs = computed<BreadcrumbItem[]>(() => {
        const currentMenu = findMenuTrail(menus.value, route.matched.at(-1)?.path ?? route.path)
        if (currentMenu.length) {
          delete currentMenu[currentMenu.length - 1].path
          return currentMenu
        }

        const { breadcrumbParentPath, title } = route.meta
        const trail = typeof breadcrumbParentPath === 'string'
          ? findMenuTrail(menus.value, breadcrumbParentPath)
          : []
        if (typeof title === 'string' && title) {
          trail.push({ key: route.path, label: title })
        }
        return trail
      })

      function handleSelect(path: string) {
        if (!path || path === route.path) return
        router.push(menuTarget(path))
      }

      return {
        breadcrumbs,
        handleSelect,
      }
    },
  })
</script>

<style lang="less" scoped>
  .mango-breadcrumb {
    display: flex;
    align-items: center;
    flex-wrap: nowrap;
    min-width: 0;
    overflow: hidden;
    font-size: 14px;
  }

  .mango-breadcrumb :deep(.arco-breadcrumb-item) {
    min-width: 0;
    overflow: hidden;
  }

  .mango-breadcrumb-link,
  .mango-breadcrumb-text {
    display: block;
    max-width: 100%;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
  }

  .mango-breadcrumb-link {
    padding: 0;
    border: 0;
    background: transparent;
    color: var(--m-muted);
    cursor: pointer;
    font: inherit;
    line-height: inherit;
  }

  .mango-breadcrumb-link:hover {
    color: var(--m-primary);
  }

  .mango-breadcrumb-text {
    color: var(--m-text);
  }
</style>
