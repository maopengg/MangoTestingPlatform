<template>
  <!--  <div class="h-full-vh">-->
  <router-view v-slot="{ Component, route }">
    <keep-alive :include="retainedNames">
      <component
        v-if="activeView"
        :is="activeView.component"
        :key="activeView.name"
        :route="route"
      >
        <component :is="Component" />
      </component>
    </keep-alive>
    <keep-alive :include="cacheRoutes.cachedRoutes">
      <component v-if="!activeView" :is="Component" :key="getRouteViewKey(route)" />
    </keep-alive>
  </router-view>
  <!--  </div>-->
</template>

<script lang="ts">
  import { defineComponent } from 'vue'
  import { getRouteViewKey } from '@/router/view-key'
  import useCachedRouteStore from '@/store/modules/cached-routes'
  import { useRouteViewState } from './route-view-state'

  export default defineComponent({
    name: 'Main',
    setup() {
      const viewState = useRouteViewState()
      return {
        activeView: viewState?.activeView,
        retainedNames: viewState?.retainedNames,
        cacheRoutes: useCachedRouteStore(),
        getRouteViewKey,
      }
    },
  })
</script>

<style scoped>
  .h-full-vh {
    height: calc(94vh - 45px);
  }
</style>
