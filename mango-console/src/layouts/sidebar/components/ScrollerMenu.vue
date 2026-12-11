<template>
  <component :is="tag" data-onboarding="navigation">
    <a-menu
      v-model:openKeys="defaultExpandKeys"
      v-model:selectedKeys="defaultPath"
      :collapsed="menuMode === 'horizontal' ? false : appStore.isCollapse"
      :mode="menuMode"
      :theme="theme"
      v-bind="menuProps"
      @menu-item-click="onMenuClick"
    >
      <template v-for="item of menuOptions" :key="item.key">
        <template v-if="!item.children">
          <a-menu-item :key="item.key">
            <template #icon>
              <component :is="item.icon || 'icon-menu'" />
            </template>
            <span class="mango-menu-label">
              <span class="mango-menu-label__text">{{ item.label }}</span>
              <MenuStatusBadge v-if="item.isBeta" value="Beta" />
            </span>
          </a-menu-item>
        </template>
        <template v-else>
          <SubMenu :key="item.key" :menu-info="item" />
        </template>
      </template>
    </a-menu>
  </component>
</template>

<script lang="ts">
  import {
    computed,
    defineComponent,
    nextTick,
    onMounted,
    PropType,
    ref,
    shallowReactive,
    watch,
    watchEffect,
  } from 'vue'
  import { RouteRecordRaw, useRoute, useRouter } from 'vue-router'
  import { isExternal } from '@/utils/url'
  import useAppConfigStore from '@/store/modules/app-config'
  import { LayoutMode, MenuOption, SideTheme, ThemeMode } from '@/store/types'
  import { transfromMenu } from '@/store/modules/help'
  import { useMenuRouteTarget } from '../../route-view-state'
  import MenuStatusBadge from './MenuStatusBadge.vue'

  export default defineComponent({
    name: 'ScrollerMenu',
    components: { MenuStatusBadge },
    props: {
      routes: {
        type: Array as PropType<Array<RouteRecordRaw>>,
        require: true,
        default: () => [],
      },
      mode: {
        type: String as PropType<'vertical' | 'pop' | 'horizontal' | 'popButton' | undefined>,
        default: 'vertical',
      },
      menuProps: {
        type: Object,
        default: () => ({}),
      },
    },
    emits: ['top-item-click'],
    setup(props, { emit }) {
      const appStore = useAppConfigStore()
      const menuOptions = shallowReactive<MenuOption[]>([])
      const defaultPath = ref<string[]>([])
      const defaultExpandKeys = ref<string[]>([])
      const menuMode = computed(() => props.mode)
      const currentRoute = useRoute()
      const router = useRouter()
      const menuTarget = useMenuRouteTarget()
      defaultPath.value.push(
        menuMode.value === 'vertical' ? currentRoute.path : currentRoute.matched[0].path
      )
      const tag = ref(menuMode.value === 'vertical' ? 'Scrollbar' : 'div')
      const theme = computed(() => {
        if (appStore.theme === ThemeMode.DARK) {
          return 'dark'
        }
        if (appStore.layoutMode === LayoutMode.TTB) {
          return 'light'
        }
        return appStore.sideTheme === SideTheme.IMAGE
          ? 'dark'
          : appStore.sideTheme === SideTheme.WHITE
          ? 'light'
          : 'dark'
      })
      handleExpandPath()

      function handleMenu(routes?: Array<RouteRecordRaw>) {
        menuOptions.length = 0
        const tempMenus = transfromMenu(routes || [])
        menuOptions.push(...tempMenus)
      }

      function handleExpandPath() {
        const paths = currentRoute.path.split('/')
        const resultPaths = paths
          .filter((it) => !!it)
          .reduce(
            (pre, cur) => {
              pre.push(pre.slice(pre.length - 1, pre.length) + '/' + cur)
              return pre
            },
            ['']
          )
        resultPaths.forEach((it) => {
          if (it && !defaultExpandKeys.value.includes(it)) {
            defaultExpandKeys.value.push(it)
          }
        })
      }

      function onMenuClick(key: string) {
        if (menuMode.value === 'horizontal') {
          emit('top-item-click', key)
          return
        }
        if (isExternal(key)) {
          window.open(key)
        } else {
          router.push(menuTarget(key))
          if (appStore.deviceType === 'mobile') {
            appStore.toggleCollapse(true)
          }
        }
      }

      watch(
        () => currentRoute.path,
        (newVal) => {
          defaultPath.value.length = 0
          defaultPath.value.push(
            menuMode.value === 'vertical' ? newVal : currentRoute.matched[0].path
          )
          handleExpandPath()
        }
      )
      watch(
        () => props.mode,
        (newVal) => {
          newVal === 'vertical' ? 'Scrollbar' : 'div'
        }
      )
      watchEffect(() => {
        handleMenu(props.routes)
      })
      onMounted(() => {
        nextTick(() => {
          const items = document.querySelectorAll(
            '.arco-trigger-popup.arco-trigger-position-bl.arco-menu-pop-trigger'
          )
          items.forEach((it) => {
            it.setAttribute('style', 'width: 150px')
          })
        })
      })
      return {
        appStore,
        tag,
        theme,
        menuMode,
        defaultPath,
        defaultExpandKeys,
        menuOptions,
        onMenuClick,
      }
    },
  })
</script>

<style lang="less" scoped>
  :deep(.arco-menu-collapsed) {
    margin: 0 auto;
  }

  :deep(.arco-menu-vertical .arco-menu-item),
  :deep(.arco-menu-vertical .arco-menu-inline-header) {
    height: 36px;
    max-height: 36px;
    line-height: 36px;
    font-size: 14px;
  }

  :deep(.arco-menu-vertical .arco-menu-icon) {
    font-size: 16px;
  }

  :deep(.arco-menu-vertical .arco-menu-title),
  :deep(.arco-menu-vertical .arco-menu-item-inner) {
    flex: 1;
    min-width: 0;
  }

  :deep(.arco-menu-vertical .arco-menu-inner) {
    padding-top: 3px;
    padding-bottom: 3px;
  }

  .mango-menu-label {
    display: flex;
    width: 100%;
    max-width: 100%;
    min-width: 0;
    align-items: center;
    gap: 5px;
    padding-right: 3px;
  }

  .mango-menu-label__text {
    flex: 1;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  :deep(.arco-menu-collapsed .mango-menu-label) {
    display: none;
  }

  .mango-scrollbar {
    height: calc(100vh - @logoHeight) !important;
    overflow-y: auto;

    &::-webkit-scrollbar {
      width: 0;
    }
  }
</style>
