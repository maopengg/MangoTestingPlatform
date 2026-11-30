<template>
  <a-modal v-if="guide.visible && guide.phase === 'complete'" :visible="true" :width="560"
    title="已完成当前页面引导"
    :mask-closable="false" unmount-on-close @cancel="close">
    <p class="mango-guide-intro">当前功能的介绍已完成。进入其他功能时，会自动展示对应的首次引导；需要重看时，可在个人配置中清除对应引导记录。</p>
    <template #footer>
      <a-space>
        <a-link :href="homeLinks.help" target="_blank" rel="noopener noreferrer">查看帮助</a-link>
        <a-button type="primary" @click="close">知道了</a-button>
      </a-space>
    </template>
  </a-modal>
  <Teleport to="body">
    <template v-if="guide.visible && guide.phase === 'steps'">
      <div v-if="focusStyle" class="mango-guide-focus" :style="focusStyle" aria-hidden="true" />
      <section ref="panel" class="mango-guide-step" :style="panelStyle" role="dialog" aria-modal="false"
        aria-labelledby="mango-guide-title" aria-describedby="mango-guide-description" tabindex="-1" @keydown="keyboard">
        <div class="mango-guide-step__meta"><span>第 {{ guide.step + 1 }} 步 / 共 {{ steps.length }} 步</span>
          <a-button type="text" size="small" @click="close">结束引导</a-button></div>
        <h2 id="mango-guide-title">{{ current.title }}</h2>
        <p id="mango-guide-description">{{ current.description }}</p>
        <p v-if="!focusStyle" class="mango-guide-step__hint">可先了解当前说明，再继续下一步。</p>
        <a-button v-if="current.path && allowed.has(current.path) && route.path !== current.path" size="small"
          :loading="navigating" :disabled="navigating" @click="navigate">{{ current.action }}</a-button>
        <div class="mango-guide-step__actions">
          <a-button size="small" :disabled="guide.step === 0 || navigating" @click="previous">上一步</a-button>
          <a-button type="primary" size="small" :disabled="navigating" @click="next">{{ guide.step === steps.length - 1 ? '完成引导' : '下一步' }}</a-button>
        </div>
      </section>
    </template>
  </Teleport>
</template>

<script lang="ts" setup>
  import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
  import { useRoute, useRouter } from 'vue-router'
  import useGuide from '@/store/modules/user-onboarding'
  import useUser from '@/store/modules/user'
  import usePreferences from '@/store/modules/user-preferences'
  import usePermission from '@/store/modules/permission'
  import { guidePage, pageGuideSteps } from './onboarding/config'
  import { homeLinks } from '@/views/index/config'
  import { collectSearchMenus } from '@/components/forms/site-search'
  import { scaleDensityPixels } from '@/hooks/app/useDisplayDensity'
  import { reportLoadError } from '@/utils/request/load-error'

  const guide = useGuide(), user = useUser(), preferences = usePreferences(), permission = usePermission()
  const route = useRoute(), router = useRouter()
  const allowed = computed(() => new Set(collectSearchMenus(permission.getPermissionSideBar).map(item => item.path)))
  const page = computed(() => guidePage(route.path))
  const steps = computed(() => pageGuideSteps(guide.page || page.value || 'home'))
  const current = computed(() => steps.value[guide.step] || steps.value[0])
  const panel = ref<HTMLElement>(), navigating = ref(false)
  const focusStyle = ref<Record<string, string> | null>(null), panelStyle = ref<Record<string, string>>({})
  let mounted = false, stopped = false, frame = 0, navigationVersion = 0
  let retryTimer: ReturnType<typeof setTimeout> | undefined
  let observer: ResizeObserver | undefined, observed: HTMLElement | undefined
  let returnFocus: HTMLElement | null = null

  function target() {
    return current.value.targets.map(key => document.querySelector<HTMLElement>(`[data-onboarding="${key}"]`))
      .find(element => element && element.getBoundingClientRect().width > 0 && element.getBoundingClientRect().height > 0)
  }
  function measure() {
    if (!guide.visible || guide.phase !== 'steps' || document.hidden) { focusStyle.value = null; return }
    const element = target(), rect = element?.getBoundingClientRect(), gap = scaleDensityPixels(12)
    const width = panel.value?.offsetWidth || scaleDensityPixels(360), height = panel.value?.offsetHeight || scaleDensityPixels(280)
    const viewportWidth = window.innerWidth, viewportHeight = window.innerHeight
    const inView = rect && rect.bottom > gap && rect.top < viewportHeight - gap && rect.right > gap && rect.left < viewportWidth - gap
    focusStyle.value = inView ? { left: `${Math.max(gap, rect.left)}px`, top: `${Math.max(gap, rect.top)}px`,
      width: `${Math.min(rect.right, viewportWidth - gap) - Math.max(gap, rect.left)}px`,
      height: `${Math.min(rect.bottom, viewportHeight - gap) - Math.max(gap, rect.top)}px` } : null
    let left = inView && rect.right + gap + width < viewportWidth ? rect.right + gap : inView && rect.left > width + gap ? rect.left - width - gap : (viewportWidth - width) / 2
    let top = inView ? rect.bottom + gap : (viewportHeight - height) / 2
    if (inView && top + height > viewportHeight - gap) top = rect.top - height - gap
    left = Math.max(gap, Math.min(left, viewportWidth - width - gap))
    top = Math.max(gap, Math.min(top, viewportHeight - height - gap))
    panelStyle.value = { left: `${left}px`, top: `${top}px` }
    if (element && observed !== element) { observer?.disconnect(); observer?.observe(element); observed = element }
  }
  function schedule() { cancelAnimationFrame(frame); frame = requestAnimationFrame(measure) }
  async function maybeStart() {
    clearTimeout(retryTimer)
    if (!mounted || stopped || !page.value || !user.token || !user.userId || !preferences.ready || !allowed.value.size || guide.visible || guide.loading) return
    const otherDialog = [...document.querySelectorAll<HTMLElement>('.arco-modal-wrapper, .arco-drawer')]
      .some(element => element.getBoundingClientRect().width > 0 && getComputedStyle(element).visibility !== 'hidden')
    const editing = document.activeElement?.matches('input, textarea, select, [contenteditable="true"]')
    if (document.hidden || otherDialog || editing) { retryTimer = setTimeout(maybeStart, 300); return }
    await guide.initialize(undefined, page.value)
  }
  async function close() { ++navigationVersion; navigating.value = false; await guide.finish('dismissed'); void maybeStart() }
  function next() { if (guide.step < steps.value.length - 1) guide.step++; else void guide.finish('completed') }
  function previous() { if (guide.step > 0) guide.step-- }
  async function navigate() {
    if (!current.value.path || !allowed.value.has(current.value.path) || navigating.value) return
    const version = ++navigationVersion, identity = `${user.userId}:${user.token}`
    navigating.value = true
    try {
      const destination = current.value.path
      const failure = await router.push(destination)
      if (version !== navigationVersion || identity !== `${user.userId}:${user.token}` || !guide.visible) return
      if (failure || route.path !== destination) throw new Error('Guide navigation did not reach the expected page')
      await nextTick()
      target()?.scrollIntoView({ block: 'nearest', behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' })
      schedule()
    } catch (error) { if (version === navigationVersion) reportLoadError(error, '引导页面打开失败，可继续下一步') }
    finally { if (version === navigationVersion) navigating.value = false }
  }
  function keyboard(event: KeyboardEvent) {
    if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); close() }
    if (event.key !== 'Tab' || !panel.value) return
    const buttons = [...panel.value.querySelectorAll<HTMLButtonElement>('button:not(:disabled)')]
    const first = buttons[0], last = buttons[buttons.length - 1]
    if (event.shiftKey && (document.activeElement === first || document.activeElement === panel.value)) { event.preventDefault(); last?.focus() }
    else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus() }
  }
  watch(() => [user.userId, user.token], () => { ++navigationVersion; navigating.value = false; guide.reset(); void maybeStart() }, { flush: 'sync' })
  watch(() => route.path, () => {
    ++navigationVersion; navigating.value = false
    if (guide.visible) void guide.finish('dismissed')
    guide.reset()
  }, { flush: 'sync' })
  watch(() => [preferences.ready, allowed.value.size, route.fullPath], () => { void maybeStart(); schedule() })
  watch(() => [guide.visible, guide.phase, guide.step], async () => {
    if (guide.visible && !returnFocus) returnFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null
    await nextTick()
    if (guide.visible && guide.phase === 'steps') {
      target()?.scrollIntoView({ block: 'nearest', behavior: 'auto' })
      panel.value?.focus({ preventScroll: true }); schedule()
    }
    if (!guide.visible) { focusStyle.value = null; returnFocus?.isConnected && returnFocus.focus(); returnFocus = null }
  })
  onMounted(() => {
    mounted = true; observer = new ResizeObserver(schedule)
    window.addEventListener('resize', schedule); window.addEventListener('scroll', schedule, true)
    document.addEventListener('visibilitychange', schedule); window.addEventListener('mango-density-change', schedule)
    void nextTick(maybeStart)
  })
  onBeforeUnmount(() => {
    stopped = true; ++navigationVersion; clearTimeout(retryTimer); cancelAnimationFrame(frame); observer?.disconnect(); guide.reset()
    window.removeEventListener('resize', schedule); window.removeEventListener('scroll', schedule, true)
    document.removeEventListener('visibilitychange', schedule); window.removeEventListener('mango-density-change', schedule)
  })
</script>

<style scoped>
  .mango-guide-intro { margin: 0 0 16px; color: var(--m-text-2); line-height: 1.7; }
  .mango-guide-focus { position: fixed; z-index: 1999; border: 2px solid var(--m-primary); border-radius: 6px; pointer-events: none; box-shadow: 0 0 0 9999px var(--m-overlay-mask); }
  .mango-guide-step { position: fixed; z-index: 2000; box-sizing: border-box; width: 360px; max-width: calc(100vw - 24px); max-height: calc(100dvh - 24px); overflow: auto; padding: 18px; border: 1px solid var(--m-border); border-radius: 8px; background: var(--m-surface); color: var(--m-text); box-shadow: 0 8px 28px var(--m-overlay-mask); }
  .mango-guide-step__meta { display: flex; justify-content: space-between; align-items: center; color: var(--m-muted); font-size: 12px; }
  .mango-guide-step h2 { margin: 10px 0; font-size: 16px; line-height: 1.5; }
  .mango-guide-step p { margin: 0 0 14px; font-size: 14px; line-height: 1.7; }
  .mango-guide-step .mango-guide-step__hint { color: var(--m-muted); font-size: 12px; }
  .mango-guide-step__actions { display: flex; justify-content: flex-end; gap: 8px; margin-top: 18px; }
</style>
