<template>
  <a-card :body-style="{ padding: 0 }" :bordered="false">
    <div class="mango-nav-bar-wrapper">
      <Humburger />
      <div v-if="appStore.deviceType !== 'mobile'" class="mango-nav-breadcrumb">
        <Breadcrumb />
      </div>
      <RealtimeFeedbackStatus />
      <div class="mango-right-wrapper">
        <ActionItems />
      </div>
      <div class="mango-avatar-wrapper">
        <TestEnvironment />
      </div>
      <div class="mango-avatar-wrapper">
        <VAWavatar />
      </div>
    </div>
  </a-card>
</template>

<script lang="ts">
  import useAppConfigStore from '@/store/modules/app-config'
  import { defineComponent } from 'vue'
  import TestEnvironment from '@/layouts/avatar/testing-environment.vue'
  import VAWavatar from '@/layouts/avatar/index.vue'
  import RealtimeFeedbackStatus from '@/components/feedback/RealtimeFeedbackStatus.vue'

  export default defineComponent({
    name: 'NavBar',
    components: { VAWavatar, TestEnvironment, RealtimeFeedbackStatus },
    setup() {
      const appStore = useAppConfigStore()
      return {
        appStore,
      }
    },
  })
</script>

<style lang="less" scoped>
  .mango-nav-bar-wrapper {
    height: @logoHeight;
    max-height: @logoHeight;
    min-height: @logoHeight;
    overflow: hidden;
    box-sizing: border-box;
    display: flex;
    align-items: center;
    color: var(--m-layout-header-text);
    border-bottom: 1px solid var(--m-layout-header-border);
    background: var(--m-layout-header-bg);

    .mango-nav-breadcrumb {
      flex: 0 1 clamp(200px, 20vw, 300px);
      min-width: 0;
      overflow: hidden;
    }

    .mango-avatar-wrapper {
      padding-right: 18px;
      margin-left: 9px;
    }

    .mango-right-wrapper {
      height: 100%;
      flex-shrink: 0;
    }
  }
</style>
