<template>
  <aside class="api-info-version-panel">
    <div class="version-panel-head">
      <div>
        <strong>版本</strong>
        <small>选择后查看对应配置</small>
      </div>
      <a-space size="mini">
        <a-button
          size="mini"
          type="outline"
          @click="openCompareDrawer"
          data-testid="qa-views-apitest-info-details-components-apiinfoversionpanel-button-版本比对"
          >版本比对</a-button
        >
      </a-space>
    </div>
    <mango-panel-spin :loading="loading || selecting" class="version-panel-list">
      <div class="version-panel-scroll">
        <button
          type="button"
          class="version-card current-version-card"
          :class="{ active: selectedKey === 'current' }"
          :disabled="selecting || busy"
          @click="selectedKey !== 'current' && selectCurrent()"
        >
          <div class="version-card-head">
            <strong>当前配置</strong>
            <a-tag size="small" color="blue">编辑态</a-tag>
          </div>
          <small>{{ currentVersionSummary }}</small>
          <small>创建人：{{ draftRevision?.created_by_name || '未记录' }}</small>
          <small>编辑人：{{ currentPayload?.update_user?.name || draftRevision?.updated_by_name || '未记录' }}</small>
          <small>调试通过后冻结配置</small>
        </button>

        <a-popover
          v-for="revision in revisions"
          :key="revision.id"
          position="right"
          :popup-visible="activePopoverKey === getRevisionPopoverKey(revision)"
          content-class="version-detail-popover"
        >
          <button
            type="button"
            class="version-card"
            :class="{ active: selectedKey === `revision-${revision.id}` }"
            :disabled="selecting || busy"
            @click="selectRevision(revision)"
            @mouseenter="startVersionPopoverTimer(getRevisionPopoverKey(revision))"
            @mousemove="restartVersionPopoverTimer(getRevisionPopoverKey(revision))"
            @mouseleave="hideVersionPopover(getRevisionPopoverKey(revision))"
          >
            <div class="version-card-head">
              <strong>{{ getRevisionTitle(revision) }}</strong>
              <a-tag size="small" :color="revisionStatus[revision.status].color">
                {{ revisionStatus[revision.status].label }}
              </a-tag>
            </div>
            <small>创建人：{{ revision.created_by_name || '未记录' }}</small>
            <small>编辑人：{{ revision.updated_by_name || '未记录' }}</small>
            <small>{{ getRevisionUpdateTimeMeta(revision) }}</small>
          </button>
          <template #content>
            <div
              class="version-popover-content"
              @mouseenter="keepVersionPopover(getRevisionPopoverKey(revision))"
              @mouseleave="hideVersionPopover(getRevisionPopoverKey(revision))"
            >
              <div class="version-popover-title">{{ getRevisionTitle(revision) }}</div>
              <dl class="version-popover-list">
                <div
                  v-for="item in getRevisionPopoverItems(revision)"
                  :key="item.label"
                  class="version-popover-row"
                >
                  <dt>{{ item.label }}</dt>
                  <dd>{{ item.value }}</dd>
                </div>
              </dl>
            </div>
          </template>
        </a-popover>
      </div>
    </mango-panel-spin>
    <div
      class="version-state-notice"
      :class="{ warning: hasUnpublishedChanges }"
      role="status"
      aria-live="polite"
    >
      <strong>{{ versionStateTitle }}</strong>
      <span>{{ versionStateDescription }}</span>
    </div>
    <div class="api-info-version-actions">
      <a-button
        v-if="selectedKey === 'current'"
        long
        :disabled="busy"
        :loading="creatingRevision"
        @click="createRevision"
        data-testid="qa-views-apitest-info-details-components-apiinfoversionpanel-button-冻结配置"
      >
        冻结配置
      </a-button>
      <a-button
        v-if="selectedRevision && selectedRevision.status !== 'published'"
        long
        :disabled="busy"
        type="primary"
        :loading="publishing"
        @click="publishSelected"
      >
        {{ selectedRevision.version_no !== null ? '设为当前发布' : `发布 ${nextReleaseLabel}` }}
      </a-button>
      <a-button
        v-if="selectedRevision"
        long
        :disabled="busy"
        :loading="checkingOut"
        @click="checkoutSelectedRevision"
        data-testid="qa-views-apitest-info-details-components-apiinfoversionpanel-button-迁出到编辑态"
      >
        迁出到编辑态
      </a-button>
      <a-button
        v-if="canDeleteRevision(selectedRevision)"
        long
        :disabled="busy"
        status="danger"
        :loading="deletingRevision"
        @click="deleteSelectedRevision"
        data-testid="qa-views-apitest-info-details-components-apiinfoversionpanel-button-删除未发布配置"
      >
        {{ selectedRevision.status === 'frozen' ? '删除冻结配置' : '删除历史正式版' }}
      </a-button>
    </div>
  </aside>
  <ApiVersionCompareDrawer
    :key="`compare-${windowSession}`"
    v-model:visible="compareDrawerVisible"
    left-title="当前编辑态"
    :left-payload="apiInfoCompareLeftPayload"
    :targets="apiInfoCompareTargets"
    :load-target-payload="loadApiInfoCompareTarget"
  />
  <ExecutionResultHistoryDrawer
    :key="`history-${windowSession}`"
    v-model:visible="resultHistoryVisible"
    :title="resultHistoryTitle"
    :query="resultHistoryQuery"
  />
</template>

<script setup lang="ts">
  import { computed, onBeforeUnmount, onDeactivated, onActivated, ref, watch } from 'vue'
  import { Message, Modal } from '@arco-design/web-vue'
  import ApiVersionCompareDrawer from '@/components/business/apitest/ApiVersionCompareDrawer.vue'
  import ExecutionResultHistoryDrawer from '@/components/business/execution/ExecutionResultHistoryDrawer.vue'
  import type { ApiVersionCompareTarget } from '@/types/apitest/version-compare'
  import {
    checkoutApiInfoVersion,
    createApiInfoVersion,
    deleteApiInfoVersion,
    getApiInfoVersionDetail,
    getApiInfoVersionList,
    publishApiInfoVersion,
  } from '@/api/apitest/info-version'
  import type { ApiInfoVersionRow } from '@/api/apitest/info-version-types'
  import { normalizeApiInfoRecord } from '../record'

  import {
    cloneLosslessJson,
    isLosslessJsonNumber,
    stringifyLosslessJson,
  } from '@/utils/serialization/lossless-json'
  import { apiInfoEditableFields } from '../config'
  import type { ApiInfoRecord, ApiVersionSelection } from '../types'
  import type { ApiInfoVersionDetail } from '@/api/apitest/info-version-types'

  const props = defineProps<{
    apiInfoId: number | string
    currentPayload?: Partial<ApiInfoRecord> | null
    beforeAction?: () => Promise<unknown>
  }>()
  const emit = defineEmits<{
    (event: 'select', value: ApiVersionSelection): void
    (event: 'checkout'): void
  }>()
  const revisions = ref<ApiInfoVersionRow[]>([])
  const draftRevision = ref<ApiInfoVersionRow | null>(null)
  const revisionStatus = {
    draft: { label: '编辑态', color: 'blue' },
    frozen: { label: '已冻结', color: 'orange' },
    published: { label: '已发布', color: 'green' },
    deprecated: { label: '历史正式版', color: 'gray' },
  } satisfies Record<ApiInfoVersionRow['status'], { label: string; color: string }>
  const selectedKey = ref('current')
  const loading = ref(false)
  const selecting = ref(false)
  const creatingRevision = ref(false)
  const checkingOut = ref(false)
  const publishing = ref(false)
  const deletingRevision = ref(false)
  const compareDrawerVisible = ref(false)
  const resultHistoryVisible = ref(false)
  const publishedRevisionPayload = ref<Record<string, unknown> | null>(null)
  const publishedRevisionPayloadLoaded = ref(false)
  const activePopoverKey = ref('')
  let popoverTimer: ReturnType<typeof setTimeout> | null = null
  let popoverCloseTimer: ReturnType<typeof setTimeout> | null = null
  let selectRequestSeq = 0

  const selectedRevision = computed(() => {
    if (!selectedKey.value.startsWith('revision-')) return null
    const revisionId = Number(selectedKey.value.replace('revision-', ''))
    return revisions.value.find((item) => item.id === revisionId) || null
  })
  const currentRelease = computed(() => revisions.value.find((item) => item.status === 'published'))
  const hasUnpublishedChanges = computed(() => {
    if (!currentRelease.value) return true
    if (!publishedRevisionPayloadLoaded.value || !publishedRevisionPayload.value) return false
    return (
      stableSerialize(pickApiInfoEditablePayload(props.currentPayload)) !==
      stableSerialize(publishedRevisionPayload.value)
    )
  })
  const currentVersionSummary = computed(() => {
    if (!currentRelease.value) return '当前配置尚未形成正式版本'
    if (!publishedRevisionPayloadLoaded.value) return '发布快照暂不可用'
    if (hasUnpublishedChanges.value) {
      return `与 ${getRevisionTitle(currentRelease.value)} 不一致`
    }
    return `与 ${getRevisionTitle(currentRelease.value)} 一致`
  })
  const versionStateTitle = computed(() => {
    if (!currentRelease.value) return '当前接口尚未发布'
    if (!publishedRevisionPayloadLoaded.value) return '发布快照暂不可用'
    return hasUnpublishedChanges.value ? '当前修改尚未发布' : '当前编辑态与发布版本一致'
  })
  const versionStateDescription = computed(() => {
    if (!currentRelease.value) return '冻结配置并发布后，才能作为正式版本供用例选择。'
    if (hasUnpublishedChanges.value) {
      return '需冻结配置并发布新版本；已有用例仍使用原接口版本。'
    }
    return '后续修改只保存到编辑态，不会直接覆盖已发布版本。'
  })
  const nextReleaseLabel = computed(() => {
    const latestVersionNo = revisions.value.reduce(
      (maximum, item) => Math.max(maximum, item.version_no || 0),
      0
    )
    return `V${latestVersionNo + 1}`
  })
  const apiInfoCompareLeftPayload = computed(() => pickApiInfoEditablePayload(props.currentPayload))
  const apiInfoCompareTargets = computed<ApiVersionCompareTarget[]>(() =>
    revisions.value.map((revision) => ({
      key: `revision-${revision.id}`,
      label: getRevisionTitle(revision),
    }))
  )
  const resultHistoryTitle = computed(
    () =>
      `接口执行历史：${
        selectedRevision.value ? getRevisionTitle(selectedRevision.value) : '当前编辑态'
      }`
  )
  const resultHistoryQuery = computed(() => ({
    target_type: 'api_info',
    target_id: props.apiInfoId,
    ...(selectedRevision.value
      ? { release_id: selectedRevision.value.id }
      : { release_id_isnull: 1 }),
  }))

  function stableSerialize(value: unknown): string {
    if (Array.isArray(value)) {
      return stringifyLosslessJson(value.map((item) => stableValue(item))) || ''
    }
    return stringifyLosslessJson(stableValue(value)) || ''
  }

  function stableValue(value: unknown): unknown {
    if (isLosslessJsonNumber(value)) return value
    if (Array.isArray(value)) return value.map((item) => stableValue(item))
    if (value && typeof value === 'object') {
      return Object.keys(value as Record<string, unknown>)
        .sort()
        .reduce<Record<string, unknown>>((result, key) => {
          result[key] = stableValue((value as Record<string, unknown>)[key])
          return result
        }, {})
    }
    return value
  }

  let active = true,
    generation = 0,
    listRequest = 0,
    publishedRequest = 0
  let confirmation: ReturnType<typeof Modal.confirm> | null = null
  const windowSession = ref(0)
  const busy = computed(
    () => creatingRevision.value || checkingOut.value || publishing.value || deletingRevision.value
  )
  function current(token: number) {
    return active && generation === token
  }
  function pickApiInfoEditablePayload(payload: Partial<ApiInfoRecord> | null | undefined) {
    return Object.fromEntries(
      Object.entries(payload || {}).filter(([key]) => apiInfoEditableFields.includes(key))
    )
  }
  function unwrap<T>(response: { data?: T } | T): T {
    return ((response as { data?: T })?.data ?? response) as T
  }
  function selectCurrent() {
    if (!active) return
    selectRequestSeq++
    selecting.value = false
    selectedKey.value = 'current'
    emit('select', {
      kind: 'current',
      id: Number(props.apiInfoId),
      label: '当前编辑态',
      payload: cloneLosslessJson(props.currentPayload || {}),
    })
  }
  async function selectRevision(revision: ApiInfoVersionRow) {
    if (selecting.value || busy.value || !active) return
    const token = generation,
      request = ++selectRequestSeq,
      previous = selectedKey.value
    selectedKey.value = `revision-${revision.id}`
    selecting.value = true
    try {
      try { await props.beforeAction?.() } catch { /* 只读查看不被之前的保存失败阻止。 */ }
      if (!current(token) || request !== selectRequestSeq) return
      const detail = unwrap<ApiInfoVersionDetail>(await getApiInfoVersionDetail(revision.id))
      if (!current(token) || request !== selectRequestSeq) return
      emit('select', {
        kind: 'release',
        id: revision.id,
        label: getRevisionTitle(revision),
        payload: normalizeApiInfoRecord(detail.configuration, props.apiInfoId),
      })
    } catch {
      if (current(token) && request === selectRequestSeq) selectedKey.value = previous
    } finally {
      if (current(token) && request === selectRequestSeq) selecting.value = false
    }
  }
  async function refresh() {
    if (!props.apiInfoId || !active) return
    const token = generation,
      request = ++listRequest,
      target = props.apiInfoId
    loading.value = true
    try {
      const rows = unwrap<ApiInfoVersionRow[]>(await getApiInfoVersionList(target)) || []
      if (!current(token) || request !== listRequest) return
      draftRevision.value = rows.find((item) => item.status === 'draft') ?? null
      revisions.value = rows.filter((item) => item.status !== 'draft')
      await loadPublishedRevisionPayload()
      if (!current(token) || request !== listRequest) return
      if (!selectedKey.value || selectedKey.value === 'current' || !selectedRevision.value)
        selectCurrent()
      return true
    } catch {
      /* 公共请求层反馈错误，保留版本列表。 */
    } finally {
      if (current(token) && request === listRequest) loading.value = false
    }
  }
  async function loadPublishedRevisionPayload() {
    const token = generation,
      request = ++publishedRequest,
      revision = currentRelease.value
    publishedRevisionPayload.value = null
    publishedRevisionPayloadLoaded.value = false
    if (!revision) {
      publishedRevisionPayloadLoaded.value = true
      return
    }
    try {
      const detail = unwrap<ApiInfoVersionDetail>(await getApiInfoVersionDetail(revision.id))
      if (!current(token) || request !== publishedRequest) return
      publishedRevisionPayload.value = pickApiInfoEditablePayload(
        detail.configuration
      )
      publishedRevisionPayloadLoaded.value = true
    } catch {
      /* 快照不可用时不声称编辑态与发布版本一致。 */
    }
  }
  async function createRevision() {
    if (busy.value || !active) return
    const token = generation,
      target = props.apiInfoId
    creatingRevision.value = true
    try {
      await props.beforeAction?.()
      if (!current(token)) return
      const revision = unwrap<ApiInfoVersionRow>(
        await createApiInfoVersion(target)
      )
      if (!current(token)) return
      Message.success('已从当前编辑态冻结配置，尚未发布')
      await refresh()
      if (!current(token)) return
      const row = revisions.value.find((item) => item.id === revision.id)
      creatingRevision.value = false
      if (row) await selectRevision(row)
    } catch {
      /* 公共请求层反馈错误，可重新冻结配置。 */
    } finally {
      creatingRevision.value = false
    }
  }
  function confirmRevision(action: 'publish' | 'checkout' | 'delete') {
    const revision = selectedRevision.value
    if (
      !revision ||
      busy.value ||
      confirmation ||
      !active ||
      (action === 'delete' && !canDeleteRevision(revision))
    )
      return
    const token = generation,
      target = props.apiInfoId,
      revisionId = revision.id
    const pending =
      action === 'publish' ? publishing : action === 'checkout' ? checkingOut : deletingRevision
    const deleteTarget = revision.status === 'frozen' ? '冻结配置' : '历史正式版'
    const deleteLabel = revision.status === 'frozen' ? `#${revision.id}` : getRevisionTitle(revision)
    const config =
      action === 'publish'
        ? {
            title: '发布接口版本',
            content: revision.version_no !== null
              ? '确认将该版本设为当前发布吗？已有用例不会自动切换到该版本。'
              : '确认发布该修订为正式版本吗？已有用例不会自动切换到新版本。',
            okText: '确认发布',
          }
        : action === 'checkout'
        ? {
            title: '迁出到编辑态',
            content: '迁出后将覆盖当前配置，原版本会保留，是否继续？',
            okText: '确认迁出',
          }
        : {
            title: `删除${deleteTarget}`,
            content: `确认删除${deleteTarget} ${deleteLabel} 吗？删除后不可恢复。`,
            okText: '确认删除',
          }
    const modal = Modal.confirm({
      ...config,
      okButtonProps: action === 'delete' ? { status: 'danger' } : undefined,
      async onBeforeOk() {
        if (!current(token) || busy.value) return false
        pending.value = true
        try {
          await props.beforeAction?.()
          if (!current(token)) return false
          if (action === 'publish') await publishApiInfoVersion(target, revisionId)
          else if (action === 'checkout') await checkoutApiInfoVersion(target, revisionId)
          else await deleteApiInfoVersion(target, revisionId)
          if (!current(token)) return true
          Message.success(
            action === 'publish'
              ? '已发布；已有用例版本未变'
              : action === 'checkout'
              ? '已迁出到编辑态'
              : `${deleteTarget}已删除`
          )
          if (action === 'checkout') {
            emit('checkout')
            return true
          }
          if (action === 'delete') selectedKey.value = 'current'
          await refresh()
          return true
        } catch {
          return false
        } finally {
          pending.value = false
        }
      },
      onClose() {
        if (confirmation === modal) confirmation = null
      },
    })
    confirmation = modal
  }
  function publishSelected() {
    confirmRevision('publish')
  }
  function checkoutSelectedRevision() {
    confirmRevision('checkout')
  }
  async function deleteSelectedRevision() {
    const revision = selectedRevision.value
    if (!canDeleteRevision(revision) || busy.value || confirmation || !active) return
    const revisionId = revision.id
    const token = generation
    deletingRevision.value = true
    try {
      if (!(await refresh())) return
    } finally {
      deletingRevision.value = false
    }
    if (!current(token)) return
    if (!revisions.value.some((item) => item.id === revisionId)) {
      Message.warning('该版本已不在当前列表，请重新选择')
      return
    }
    if (selectedRevision.value?.id !== revisionId) return
    if (!canDeleteRevision(selectedRevision.value)) {
      Message.warning('版本状态已更新，当前状态不可删除')
      return
    }
    confirmRevision('delete')
  }
  function openCompareDrawer() {
    compareDrawerVisible.value = true
  }
  function openResultHistoryDrawer() {
    resultHistoryVisible.value = true
  }
  async function loadApiInfoCompareTarget(target: ApiVersionCompareTarget) {
    if (target.payload) return target.payload
    const token = generation,
      revisionId = Number(target.key.replace('revision-', ''))
    const detail = unwrap<ApiInfoVersionDetail>(await getApiInfoVersionDetail(revisionId))
    if (!current(token)) return {}
    return pickApiInfoEditablePayload(detail.configuration)
  }
  function close() {
    active = false
    generation++
    listRequest++
    publishedRequest++
    selectRequestSeq++
    loading.value = false
    selecting.value = false
    compareDrawerVisible.value = false
    resultHistoryVisible.value = false
    windowSession.value++
    confirmation?.close()
    confirmation = null
    clearVersionPopoverTimer()
    clearVersionPopoverCloseTimer()
    activePopoverKey.value = ''
  }
  watch(
    selectedKey,
    () => {
      compareDrawerVisible.value = false
      resultHistoryVisible.value = false
    },
    { flush: 'sync' }
  )
  watch(
    [compareDrawerVisible, resultHistoryVisible],
    ([compare, history], [oldCompare, oldHistory]) => {
      if ((oldCompare && !compare) || (oldHistory && !history)) windowSession.value++
    }
  )
  watch(
    () => props.apiInfoId,
    () => {
      close()
      active = true
      revisions.value = []
      draftRevision.value = null
      selectedKey.value = 'current'
      publishedRevisionPayload.value = null
      publishedRevisionPayloadLoaded.value = false
      void refresh()
    },
    { immediate: true }
  )
  onBeforeUnmount(close)
  onDeactivated(close)
  onActivated(() => {
    if (!active) {
      active = true
      void refresh()
    }
  })
  defineExpose({ refresh, openResultHistoryDrawer, close })
  function canDeleteRevision(
    revision: ApiInfoVersionRow | null
  ): revision is ApiInfoVersionRow & { status: 'frozen' | 'deprecated' } {
    return revision?.status === 'frozen' || revision?.status === 'deprecated'
  }

  function getRevisionTitle(revision: ApiInfoVersionRow) {
    if (revision.version_no === null) return '冻结配置'
    return revision.version_label || `V${revision.version_no}`
  }

  function getRevisionUpdateTimeMeta(revision: ApiInfoVersionRow) {
    return `创建时间：${revision.create_time || '-'}`
  }

  function getRevisionPopoverKey(revision: ApiInfoVersionRow) {
    return `revision-${revision.id}`
  }

  function getRevisionPopoverItems(version: ApiInfoVersionRow) {
    return [
      { label: '类型', value: version.version_no !== null ? '发布版本' : '冻结配置' },
      { label: '状态', value: revisionStatus[version.status].label },
      { label: '版本ID', value: version.id },
      { label: '创建人', value: version.created_by_name || '未记录' },
      { label: '编辑人', value: version.updated_by_name || '未记录' },
      { label: '发布人', value: version.published_by_name || '-' },
      { label: '创建时间', value: version.create_time },
    ]
  }

  function clearVersionPopoverTimer() {
    if (popoverTimer) {
      clearTimeout(popoverTimer)
      popoverTimer = null
    }
  }

  function clearVersionPopoverCloseTimer() {
    if (popoverCloseTimer) {
      clearTimeout(popoverCloseTimer)
      popoverCloseTimer = null
    }
  }

  function startVersionPopoverTimer(key: string) {
    clearVersionPopoverTimer()
    clearVersionPopoverCloseTimer()
    popoverTimer = setTimeout(() => {
      activePopoverKey.value = key
    }, 1000)
  }

  function restartVersionPopoverTimer(key: string) {
    if (activePopoverKey.value === key) return
    startVersionPopoverTimer(key)
  }

  function hideVersionPopover(key: string) {
    clearVersionPopoverTimer()
    clearVersionPopoverCloseTimer()
    popoverCloseTimer = setTimeout(() => {
      if (activePopoverKey.value === key) activePopoverKey.value = ''
    }, 160)
  }

  function keepVersionPopover(key: string) {
    clearVersionPopoverCloseTimer()
    activePopoverKey.value = key
  }
</script>

<style scoped>
  .api-info-version-panel {
    display: flex;
    height: 100%;
    min-height: 0;
    overflow: hidden;
    flex-direction: column;
    border: 1px solid var(--m-border);
    border-radius: var(--m-radius-md);
    background: var(--m-surface);
  }
  .version-panel-head {
    display: flex;
    flex-shrink: 0;
    align-items: flex-start;
    justify-content: space-between;
    gap: 8px;
    padding: 12px;
  }
  .version-panel-head strong {
    display: block;
    color: var(--m-text);
    font-size: 15px;
    font-weight: 600;
    line-height: 22px;
  }
  .version-panel-head small {
    display: block;
    margin-top: 2px;
    color: var(--m-muted);
    font-size: 12px;
    line-height: 18px;
  }
  .version-panel-list {
    display: flex;
    flex: 1 1 auto;
    width: 100%;
    height: 100%;
    min-height: 0;
    overflow: hidden;
  }
  .version-panel-list :deep(> .mango-panel-spin__content) {
    display: flex;
    flex: 1;
    width: 100%;
    min-height: 0;
  }
  .version-panel-scroll {
    display: flex;
    flex: 1;
    width: 100%;
    flex-direction: column;
    gap: 8px;
    min-height: 0;
    box-sizing: border-box;
    padding: 4px 12px 12px;
    overflow-x: hidden;
    overflow-y: auto;
  }
  .version-panel-scroll :deep(.arco-trigger) {
    width: 100%;
  }
  .version-card {
    display: flex;
    flex: none;
    width: 100%;
    margin: 0;
    flex-direction: column;
    gap: 6px;
    padding: 10px;
    border: 1px solid var(--m-border);
    border-radius: var(--m-radius-md);
    background: var(--m-surface-soft);
    color: var(--m-text-2);
    text-align: left;
    cursor: pointer;
    transition: border-color 0.2s ease, background 0.2s ease;
  }
  .version-card:hover {
    border-color: color-mix(in srgb, var(--m-primary) 28%, var(--m-border));
    background: var(--m-surface);
  }
  .version-card:disabled {
    cursor: wait;
    opacity: 0.72;
  }
  .version-card:disabled:hover {
    border-color: var(--m-border);
    background: var(--m-surface-soft);
  }
  .current-version-card {
    border-color: color-mix(in srgb, var(--m-warning) 18%, var(--m-border));
    background: color-mix(in srgb, var(--m-warning) 5%, var(--m-surface));
  }
  .current-version-card:hover {
    border-color: color-mix(in srgb, var(--m-warning) 32%, var(--m-border));
    background: color-mix(in srgb, var(--m-warning) 8%, var(--m-surface));
  }
  .version-card.active {
    border-color: var(--m-primary);
    background: color-mix(in srgb, var(--m-primary) 10%, var(--m-surface));
    box-shadow: inset 3px 0 0 var(--m-primary);
  }
  .version-card strong,
  .version-card small {
    display: block;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .version-card strong {
    color: var(--m-text);
    font-size: 13px;
    font-weight: 600;
    line-height: 20px;
  }
  .version-card small {
    color: var(--m-muted);
    font-size: 12px;
    line-height: 18px;
  }
  .version-card-head {
    display: flex;
    min-width: 0;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }
  .version-card-head strong {
    min-width: 0;
  }
  .api-info-version-actions {
    display: flex;
    flex-shrink: 0;
    flex-direction: column;
    gap: 8px;
    padding: 10px;
    border-top: 1px solid var(--m-border);
    background: var(--m-surface);
  }
  .version-state-notice {
    display: flex;
    flex-shrink: 0;
    margin: 0 10px 10px;
    flex-direction: column;
    gap: 2px;
    padding: 8px 10px;
    border: 1px solid var(--m-border);
    border-radius: var(--m-radius-sm);
    background: var(--m-surface-soft);
  }
  .version-state-notice.warning {
    border-color: color-mix(in srgb, var(--m-warning) 28%, var(--m-border));
    background: color-mix(in srgb, var(--m-warning) 7%, var(--m-surface));
  }
  .version-state-notice strong {
    color: var(--m-text);
    font-size: 12px;
    font-weight: 600;
    line-height: 18px;
  }
  .version-state-notice span {
    color: var(--m-muted);
    font-size: 12px;
    line-height: 18px;
  }
  .version-popover-content {
    width: 340px;
    max-height: 360px;
    overflow-y: auto;
  }
  .version-popover-title {
    margin-bottom: 8px;
    color: var(--m-text);
    font-size: 13px;
    font-weight: 600;
    line-height: 20px;
  }
  .version-popover-list {
    display: flex;
    margin: 0;
    flex-direction: column;
    gap: 6px;
  }
  .version-popover-row {
    display: grid;
    grid-template-columns: 78px minmax(0, 1fr);
    gap: 10px;
    font-size: 12px;
    line-height: 18px;
  }
  .version-popover-row dt {
    color: var(--m-muted);
  }
  .version-popover-row dd {
    margin: 0;
    color: var(--m-text-2);
    word-break: break-all;
  }
</style>
