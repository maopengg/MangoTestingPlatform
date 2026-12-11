<template>
  <div
    :class="[appStore.deviceType === 'mobile' && 'mango-is-mobile', appStore.theme]"
    class="mango-layout-container"
  >
    <template v-if="appStore.layoutMode === 'ttb'">
      <VAWHeader />
      <InnerSideBar />
    </template>
    <template v-else-if="appStore.layoutMode === 'lcr'">
      <TabSplitSideBar />
    </template>
    <template v-else>
      <SideBar />
    </template>
    <MainLayout :show-nav-bar="appStore.layoutMode !== 'ttb'" />
    <div
      v-if="appStore.deviceType === 'mobile'"
      :class="[appStore.isCollapse ? 'mango-close-shadow' : 'mango-show-shadow']"
      class="mango-mobile-shadow"
      @click="closeMenu"
    ></div>
  </div>
  <Setting ref="settingRef" />
  <SearchContent ref="searchContentRef" />
  <MangoOnboardingHost />
</template>

<script lang="ts">
  import { defineComponent, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
  import useEmit from '@/hooks/app/useEmit'
  import useAppConfigStore from '@/store/modules/app-config'
  import { applyDisplayDensity } from '@/hooks/app/useDisplayDensity'
  import { DeviceType } from '@/store/types'
  import MangoOnboardingHost from '@/components/overlays/MangoOnboardingHost.vue'
  import { provideRouteViewState } from './route-view-state'

  export default defineComponent({
    name: 'Layout',
    components: { MangoOnboardingHost },
    setup() {
      provideRouteViewState()
      const settingRef = ref()
      const searchContentRef = ref()
      const appStore = useAppConfigStore()
      const emitter = useEmit()
      emitter?.on('show-setting', () => {
        settingRef.value?.openDrawer()
      })
      emitter?.on('show-search', () => {
        searchContentRef.value?.show()
      })
      onMounted(() => {
        handleScreenResize()
        window.addEventListener('resize', handleScreenResize)
        nextTick(() => {
          applyDisplayDensity(appStore.displayDensity)
        })
      })
      onBeforeUnmount(() => {
        window.removeEventListener('resize', handleScreenResize)
      })

      function handleScreenResize() {
        const displayScale = applyDisplayDensity(appStore.displayDensity)
        const appMinWidth = 1200 * displayScale
        if (window.innerWidth < appMinWidth) {
          appStore.changeDevice(DeviceType.PC)
          appStore.toggleCollapse(false)
          return
        }
        const width = window.innerWidth
        if (width <= 768) {
          appStore.changeDevice(DeviceType.MOBILE)
          appStore.toggleCollapse(true)
        } else if (width < 992 && width > 768) {
          appStore.changeDevice(DeviceType.PAD)
          appStore.toggleCollapse(true)
        } else if (width < 1200 && width >= 992) {
          appStore.changeDevice(DeviceType.PC)
          appStore.toggleCollapse(false)
        } else {
          appStore.changeDevice(DeviceType.PC)
          appStore.toggleCollapse(false)
        }
      }

      function closeMenu() {
        appStore.toggleCollapse(true)
      }

      return {
        settingRef,
        searchContentRef,
        appStore,
        closeMenu,
      }
    },
  })
</script>

<style lang="less">
  .mango-layout-container {
    height: 100%;
    width: 100%;
    min-width: var(--m-app-min-width);
    position: relative;
    overflow-x: hidden;

    .mango-mobile-shadow {
      display: none;
    }

    .mango-layout-mode-ttb {
      margin-top: @logoHeight;
      transition: all @transitionTime;
    }
  }

  .mango-is-mobile {
    .mango-mobile-shadow {
      background-color: var(--m-overlay-mask);
      position: fixed;
      top: 0;
      left: 0;
      width: 100vw;
      height: 100vh;
      z-index: 997;
    }

    .mango-close-shadow {
      display: none;
    }

    .mango-show-shadow {
      display: block;
      opacity: 0.5;
      transition: all @transitionTime;
    }
  }
</style>
