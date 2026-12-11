import {
  computed,
  defineComponent,
  inject,
  provide,
  shallowReactive,
  watch,
  type InjectionKey,
  type PropType,
  type Ref,
} from 'vue'
import { routeLocationKey, useRoute, useRouter, type RouteLocationNormalizedLoaded } from 'vue-router'
import { getRouteViewKey } from '@/router/view-key'
import useUserStore from '@/store/modules/user'

function createRetainedRouteView(name: string) {
  return defineComponent({
    name,
    props: {
      route: { type: Object as PropType<RouteLocationNormalizedLoaded>, required: true },
    },
    setup(props, { slots }) {
      // A cached page's watchers must keep observing its own route while it is hidden.
      const viewRoute = shallowReactive({ ...props.route })
      watch(
        () => props.route,
        (route) => {
          if (route.fullPath !== viewRoute.fullPath) Object.assign(viewRoute, route)
        },
        { flush: 'sync' }
      )
      provide(routeLocationKey, viewRoute)
      return () => slots.default?.()
    },
  })
}

interface RetainedView {
  path: string
  name: string
  component: ReturnType<typeof createRetainedRouteView>
}

export function provideRouteViewState() {
  const route = useRoute()
  const router = useRouter()
  const user = useUserStore()
  const scope = computed(() => JSON.stringify([user.userId, user.roleId, user.selected_environment]))
  const views = shallowReactive(new Map<string, RetainedView>())
  const lastLocations = new Map<string, string>()
  let sequence = 0

  watch(
    [() => route.fullPath, scope],
    ([fullPath, currentScope], [, previousScope]) => {
      if (currentScope !== previousScope) {
        views.clear()
        lastLocations.clear()
      }
      if (route.path.startsWith('/redirect/')) {
        const target = router.resolve(route.path.slice('/redirect'.length))
        const path = target.matched.at(-1)?.path ?? target.path
        for (const [key, view] of views) {
          if (view.path === path) views.delete(key)
        }
        lastLocations.delete(path)
        return
      }
      if (route.path === '/redirect') return

      const path = route.matched.at(-1)?.path ?? route.path
      const key = getRouteViewKey(route)
      if (!views.has(key)) {
        const name = `RetainedRouteView${++sequence}`
        views.set(key, { path, name, component: createRetainedRouteView(name) })
      }
      lastLocations.set(path, fullPath)
    },
    { immediate: true }
  )

  provide(routeViewStateKey, {
    activeView: computed(() => views.get(getRouteViewKey(route))),
    retainedNames: computed(() => Array.from(views.values(), (view) => view.name)),
    menuTarget: (path) => lastLocations.get(path) ?? path,
  })
}

const routeViewStateKey: InjectionKey<{
  activeView: Readonly<Ref<RetainedView | undefined>>
  retainedNames: Readonly<Ref<string[]>>
  menuTarget: (path: string) => string
}> = Symbol('routeViewState')

export function useRouteViewState() {
  return inject(routeViewStateKey, undefined)
}

export function useMenuRouteTarget() {
  return useRouteViewState()?.menuTarget ?? ((path: string) => path)
}
