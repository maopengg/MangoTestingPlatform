<template>
  <div class="case-version-sidebar">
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
          data-testid="qa-views-apitest-case-details-components-apicaseversionpanel-button-版本比对"
          >版本比对</a-button
        >
      </a-space>
    </div>

    <mango-panel-spin :loading="loading || selectingVersion" class="version-panel-list">
      <div class="version-panel-scroll">
        <button
          type="button"
          class="version-card current-version-card"
          :class="{ active: selectedKey === 'current' }"
          @click="selectCurrent"
        >
          <div class="version-card-head">
            <strong>当前配置</strong>
            <a-tag size="small" color="orange">编辑态</a-tag>
          </div>
          <small>当前工作区，可直接编辑</small>
          <small>冻结后可验证该版本；不影响当前正式版本</small>
        </button>

        <a-popover
          v-for="item in revisions"
          :key="item.id"
          position="right"
          :popup-visible="activePopoverKey === getRevisionPopoverKey(item)"
          content-class="version-detail-popover"
        >
          <button
            type="button"
            class="version-card"
            :class="{ active: selectedKey === `revision-${item.id}` }"
            @click="selectRevision(item)"
            @mouseenter="startVersionPopoverTimer(getRevisionPopoverKey(item))"
            @mousemove="restartVersionPopoverTimer(getRevisionPopoverKey(item))"
            @mouseleave="hideVersionPopover(getRevisionPopoverKey(item))"
          >
            <div class="version-card-head">
              <strong>{{ getApiCaseRevisionLabel(item) }}</strong>
              <a-tag :color="revisionStatus(item).color" size="small">
                {{ revisionStatus(item).text }}
              </a-tag>
            </div>
            <small>{{ getRevisionUserMeta(item) }}</small>
            <small>{{ getRevisionUpdateTimeMeta(item) }}</small>
          </button>
          <template #content>
            <div
              class="version-popover-content"
              @mouseenter="keepVersionPopover(getRevisionPopoverKey(item))"
              @mouseleave="hideVersionPopover(getRevisionPopoverKey(item))"
            >
              <div class="version-popover-title">{{ getApiCaseRevisionLabel(item) }}</div>
              <dl class="version-popover-list">
                <div
                  v-for="popoverItem in getRevisionPopoverItems(item)"
                  :key="popoverItem.label"
                  class="version-popover-row"
                >
                  <dt>{{ popoverItem.label }}</dt>
                  <dd>{{ popoverItem.value }}</dd>
                </div>
              </dl>
            </div>
          </template>
        </a-popover>
      </div>
    </mango-panel-spin>

    <div class="case-version-sidebar-actions">
      <a-button
        v-if="selectedKey === 'current' && !prepublishedRevision"
        long
        size="small"
        :loading="creating"
        @click="createRevisionFromCurrent"
        data-testid="qa-views-apitest-case-details-components-apicaseversionpanel-button-生成修订"
      >
        冻结草稿
      </a-button>
      <a-button
        v-if="selectedRevision?.status === 'frozen' && !prepublishedRevision"
        long
        size="small"
        type="primary"
        :loading="publishing"
        @click="submitPrepublication"
      >
        提交预发布
      </a-button>
      <a-button
        v-if="selectedRevision?.status === 'prepublished'"
        long
        size="small"
        type="primary"
        :loading="publishing"
        @click="approvePrepublication"
      >
        通过并发布 {{ nextReleaseLabel }}
      </a-button>
      <a-button
        v-if="selectedRevision?.status === 'prepublished'"
        long
        size="small"
        :loading="revertingPrepublication"
        @click="revertPrepublication"
      >
        退回未发布
      </a-button>
      <a-button
        v-if="selectedRevision && !prepublishedRevision"
        long
        size="small"
        :loading="checkingOut"
        @click="checkoutSelectedRevision"
        data-testid="qa-views-apitest-case-details-components-apicaseversionpanel-button-迁出到编辑态"
      >
        迁出到编辑态
      </a-button>
      <a-button
        v-if="selectedRevision?.status === 'published'"
        long
        size="small"
        status="danger"
        :loading="unpublishing"
        @click="unpublishSelected"
      >
        取消发布
      </a-button>
      <a-button
        v-if="canDeleteSelectedRevision"
        long
        size="small"
        status="danger"
        :loading="deleting"
        @click="deleteSelectedRevision"
        data-testid="qa-views-apitest-case-details-components-apicaseversionpanel-button-删除修订"
      >
        {{ selectedRevision?.version_no === null ? '删除冻结版本' : '删除历史版本' }}
      </a-button>
    </div>
  </div>
  <ApiVersionCompareDrawer
    :key="`compare-${caseId}-${compareSession}`"
    v-model:visible="compareDrawerVisible"
    left-title="当前编辑态"
    :left-payload="currentPayload || {}"
    :targets="apiCaseCompareTargets"
    :load-target-payload="loadApiCaseCompareTarget"
  />
  <ExecutionResultHistoryDrawer
    :key="`history-${caseId}-${historySession}`"
    v-model:visible="resultHistoryVisible"
    :title="resultHistoryTitle"
    :case-id="caseId"
    :query="resultHistoryQuery"
    @show-trace="(query) => emit('show-trace', query)"
  />
  <CasePublicationReviewModal
    v-if="panelActive"
    :key="caseId"
    ref="publicationReviewRef"
    @published="onReviewPublished"
  />
</template>

<script lang="ts" setup>
  import CasePublicationReviewModal from '@/components/business/publication/CasePublicationReviewModal.vue'
  import { computed, onBeforeUnmount, onMounted, onActivated, onDeactivated, ref, watch } from 'vue'
  import { Message, Modal } from '@arco-design/web-vue'
  import ApiVersionCompareDrawer from '@/components/business/apitest/ApiVersionCompareDrawer.vue'
  import ExecutionResultHistoryDrawer from '@/components/business/execution/ExecutionResultHistoryDrawer.vue'
  import {
    checkoutApiCaseVersion,
    freezeApiCaseDraft,
    deleteApiCaseVersion,
    getApiCaseVersionDetail,
    getApiCaseVersions,
    revertApiCasePrepublication,
    submitApiCasePrepublication,
    unpublishApiCaseRelease,
  } from '@/api/apitest/case-version'
  import type {
    ApiCaseVersionDetail,
    ApiCaseRelease,
  } from '@/types/apitest/case-version'
  import { isApiBusinessError } from '@/api/errors'
  import type { ApiVersionCompareTarget } from '@/types/apitest/version-compare'
  import {
    getApiCaseRevisionLabel,
    toApiCaseCurrentExecutionVersion,
    toApiCaseExecutionVersion,
    type ApiCaseExecutionVersion,
  } from '@/views/apitest/case/utils/api-case-revision'

  const props = defineProps<{
    caseId: number | string
    currentPayload?: Record<string, unknown> | null
    expectedUpdateTime?: string | null
  }>()
  const emit = defineEmits<{
    (event: 'select', version: ApiCaseExecutionVersion): void
    (event: 'detail', detail: ApiCaseVersionDetail): void
    (event: 'current'): void
    (event: 'execute', version: ApiCaseExecutionVersion): void
    (event: 'published'): void
    (event: 'show-trace', query: { result_id: number | string }): void
  }>()

  const revisions = ref<ApiCaseRelease[]>([])
  const selectedKey = ref('current')
  const loading = ref(false)
  const creating = ref(false)
  const publishing = ref(false)
  const publicationReviewRef = ref<InstanceType<typeof CasePublicationReviewModal> | null>(null)
  async function onReviewPublished() {
    await refresh()
    emit('published')
  }
  const revertingPrepublication = ref(false)
  const unpublishing = ref(false)
  const checkingOut = ref(false)
  const deleting = ref(false)
  const selectingVersion = ref(false)
  const compareDrawerVisible = ref(false)
  const resultHistoryVisible = ref(false)
  const compareSession = ref(0)
  const historySession = ref(0)
  const panelActive = ref(true)
  watch(compareDrawerVisible, (visible) => {
    if (!visible) compareSession.value++
  })
  watch(resultHistoryVisible, (visible) => {
    if (!visible) historySession.value++
  })
  const activePopoverKey = ref('')
  let selectionToken = 0
  let listToken = 0
  let contextVersion = 0
  let deleteConfirmation: ReturnType<typeof Modal.confirm> | null = null
  let popoverTimer: ReturnType<typeof setTimeout> | null = null
  let popoverCloseTimer: ReturnType<typeof setTimeout> | null = null

  const selectedRevision = computed(() => {
    if (!selectedKey.value.startsWith('revision-')) return null
    const revisionId = Number(selectedKey.value.replace('revision-', ''))
    return revisions.value.find((item) => item.id === revisionId) || null
  })
  const canDeleteSelectedRevision = computed(() => {
    const status = selectedRevision.value?.status
    return status === 'frozen' || status === 'deprecated' || status === 'retired'
  })
  const prepublishedRevision = computed(
    () => revisions.value.find((item) => item.status === 'prepublished') || null
  )
  const nextReleaseLabel = computed(() => {
    const latestVersionNo = revisions.value.reduce(
      (maximum, item) => Math.max(maximum, item.version_no || 0),
      0
    )
    return `V${latestVersionNo + 1}`
  })
  const apiCaseCompareTargets = computed<ApiVersionCompareTarget[]>(() =>
    revisions.value.map((revision) => ({
      key: `revision-${revision.id}`,
      label: getApiCaseRevisionLabel(revision),
    }))
  )
  const resultHistoryTitle = computed(
    () =>
      `用例执行历史：${
        selectedRevision.value ? getApiCaseRevisionLabel(selectedRevision.value) : '当前编辑态'
      }`
  )
  const resultHistoryQuery = computed(() => ({
    target_type: 'api_case',
    target_id: props.caseId,
    ...(selectedRevision.value
      ? { release_id: selectedRevision.value.id }
      : { api_case_editing: 1 }),
  }))

  function unwrap<T>(response: Record<string, unknown> | unknown): T {
    return ((response as Record<string, unknown>)?.data ?? response) as T
  }

  function revisionStatus(item: ApiCaseRelease) {
    if (item.status === 'prepublished') return { text: '预发布', color: 'orange' }
    if (item.status === 'published') return { text: '已发布', color: 'green' }
    if (item.status === 'retired') return { text: '已取消发布', color: 'gray' }
    if (item.status === 'deprecated') return { text: '历史正式版', color: 'gray' }
    return { text: '已冻结', color: 'gray' }
  }

  async function refresh() {
    if (!props.caseId) return
    const token = ++listToken,
      caseId = props.caseId
    loading.value = true
    try {
      const items = unwrap<ApiCaseRelease[]>(await getApiCaseVersions(caseId)) || []
      if (token !== listToken || caseId !== props.caseId) return
      revisions.value = items.filter(item => item.status !== 'draft')
      if (!selectedRevision.value) selectCurrent()
      return true
    } finally {
      if (token === listToken) loading.value = false
    }
  }

  function selectCurrent() {
    selectionToken += 1
    selectedKey.value = 'current'
    selectingVersion.value = false
    emit('select', toApiCaseCurrentExecutionVersion())
    emit('current')
  }

  async function selectRevision(item: ApiCaseRelease) {
    const token = selectionToken + 1
    selectionToken = token
    selectedKey.value = `revision-${item.id}`
    emit('select', toApiCaseExecutionVersion(item))
    selectingVersion.value = true
    try {
      const detail = unwrap<ApiCaseVersionDetail>(await getApiCaseVersionDetail(item.id))
      if (token !== selectionToken || selectedKey.value !== `revision-${item.id}`) return
      emit('detail', detail)
    } finally {
      if (token === selectionToken) {
        selectingVersion.value = false
      }
    }
  }

  async function createRevisionFromCurrent() {
    if (creating.value) return
    const caseId = props.caseId,
      version = contextVersion
    const expected = props.expectedUpdateTime
    if (!expected || creating.value) return
    creating.value = true
    try {
      const revision = unwrap<ApiCaseRelease>(
        await freezeApiCaseDraft({
          case_id: Number(caseId),
          expected_update_time: expected,
        })
      )
      if (version !== contextVersion || caseId !== props.caseId) return
      Message.success('已冻结草稿，可执行该版本进行验证')
      await refresh()
      const target = revisions.value.find((item) => item.id === revision.id)
      if (target) await selectRevision(target)
    } finally {
      creating.value = false
    }
  }

  function submitPrepublication() {
    const caseId = props.caseId,
      version = contextVersion
    if (!selectedRevision.value || publishing.value) return
    const revision = selectedRevision.value
    Modal.confirm({
      title: '提交预发布',
      content: '提交的冻结版本必须完整执行通过，且与当前草稿配置一致。审核通过前，原正式版本不变。',
      okText: '提交预发布',
      async onBeforeOk() {
        if (version !== contextVersion || caseId !== props.caseId) return false
        publishing.value = true
        try {
          await submitApiCasePrepublication(Number(caseId), revision.id, revision.expected_update_time)
          if (version !== contextVersion || caseId !== props.caseId) return true
          Message.success('已提交预发布')
          await refresh()
          emit('published')
          return true
        } finally {
          publishing.value = false
        }
      },
    })
  }

  function approvePrepublication() {
    const revision = selectedRevision.value
    if (revision?.status !== 'prepublished' || publishing.value) return
    void publicationReviewRef.value?.open('api', [Number(props.caseId)])
  }

  function revertPrepublication() {
    const caseId = props.caseId,
      version = contextVersion
    const revision = selectedRevision.value
    if (revision?.status !== 'prepublished' || revertingPrepublication.value)
      return
    Modal.confirm({
      title: '退回未发布',
      content: '退回后保留该版本的执行记录，草稿重新可编辑。',
      okText: '确认退回',
      async onBeforeOk() {
        if (version !== contextVersion || caseId !== props.caseId) return false
        revertingPrepublication.value = true
        try {
          await revertApiCasePrepublication(Number(caseId), revision.expected_update_time)
          if (version !== contextVersion || caseId !== props.caseId) return true
          Message.success('已退回未发布')
          await refresh()
          emit('published')
          return true
        } finally {
          revertingPrepublication.value = false
        }
      },
    })
  }

  function unpublishSelected() {
    const caseId = props.caseId,
      version = contextVersion
    const revision = selectedRevision.value
    const release = revision
    if (release?.status !== 'published' || unpublishing.value) return
    Modal.confirm({
      title: '取消发布用例版本',
      content: `确认取消当前发布版本 ${release.version_label} 吗？取消后，定时任务将不再按已发布版本选中该 Case。`,
      okText: '确认取消',
      okButtonProps: { status: 'danger' },
      async onBeforeOk() {
        if (version !== contextVersion || caseId !== props.caseId) return false
        unpublishing.value = true
        try {
          await unpublishApiCaseRelease(Number(caseId), release.id, release.expected_update_time)
          if (version !== contextVersion || caseId !== props.caseId) return true
          Message.success('已取消发布')
          await refresh()
          emit('published')
          return true
        } catch {
          return false
        } finally {
          unpublishing.value = false
        }
      },
    })
  }

  function checkoutSelectedRevision() {
    const caseId = props.caseId
    const version = contextVersion
    const release = selectedRevision.value
    if (!release || checkingOut.value || prepublishedRevision.value) return
    Modal.confirm({
      title: '恢复为草稿',
      content: '将覆盖当前草稿，原版本与历史执行记录保留。',
      okText: '确认恢复',
      async onBeforeOk() {
        if (version !== contextVersion || caseId !== props.caseId) return false
        checkingOut.value = true
        try {
          await checkoutApiCaseVersion(Number(caseId), release.id, release.expected_update_time)
          if (version !== contextVersion || caseId !== props.caseId) return true
          Message.success('已恢复为草稿')
          selectedKey.value = 'current'
          await refresh()
          emit('published')
          return true
        } finally {
          checkingOut.value = false
        }
      },
    })
  }

  async function deleteSelectedRevision() {
    const caseId = props.caseId,
      version = contextVersion
    const revisionId = selectedRevision.value?.id
    if (!revisionId || !canDeleteSelectedRevision.value || deleting.value || deleteConfirmation) return
    deleting.value = true
    try {
      if (!(await refresh())) return
    } catch {
      return
    } finally {
      deleting.value = false
    }
    if (version !== contextVersion || caseId !== props.caseId) return
    if (!revisions.value.some((item) => item.id === revisionId)) {
      Message.warning('该版本已不在当前列表，请重新选择')
      return
    }
    const revision = selectedRevision.value
    if (revision?.id !== revisionId) return
    if (!canDeleteSelectedRevision.value) {
      Message.warning('版本状态已更新，当前状态不可删除')
      return
    }
    const deleteTarget = revision.version_no === null ? '冻结版本' : '历史版本'
    const modal = Modal.confirm({
      title: `删除${deleteTarget}`,
      content: `确认删除 ${getApiCaseRevisionLabel(revision)}（#${revision.id}）吗？删除后不可恢复。`,
      okText: '确认删除',
      okButtonProps: { status: 'danger' },
      async onBeforeOk() {
        if (version !== contextVersion || caseId !== props.caseId || deleting.value) return false
        deleting.value = true
        try {
          await deleteApiCaseVersion(Number(caseId), revision.id, revision.expected_update_time)
          if (version !== contextVersion || caseId !== props.caseId) return true
          Message.success('版本已删除')
          selectCurrent()
          await refresh().catch(() => {})
          return true
        } catch (error) {
          if (isApiBusinessError(error) && error.code === 43201) {
            if (version === contextVersion && caseId === props.caseId) {
              await refresh().catch(() => {})
            }
            return true
          }
          return false
        } finally {
          deleting.value = false
        }
      },
      onClose() {
        if (deleteConfirmation === modal) deleteConfirmation = null
      },
    })
    deleteConfirmation = modal
  }

  function openCompareDrawer() {
    compareDrawerVisible.value = true
  }

  function openResultHistoryDrawer() {
    resultHistoryVisible.value = true
  }

  async function loadApiCaseCompareTarget(target: ApiVersionCompareTarget) {
    if (target.payload) return target.payload
    const revisionId = Number(target.key.replace('revision-', ''))
    const detail = unwrap<ApiCaseVersionDetail>(await getApiCaseVersionDetail(revisionId))
    return {
      api_case: detail.configuration,
      api_case_detailed: detail.steps.map((step) => ({
        case_sort: step.case_sort,
        api_info_id: step.api_info,
        api_info_release_id: step.api_info_release_id,
        execution_config: step.execution_config,
        api_case_detailed_parameter: step.parameters.map(({ id, case_detailed, update_time, ...config }) => config),
      })),
    }
  }

  function getRevisionUserMeta(item: ApiCaseRelease) {
    return item.published_by_name ? `发布人：${item.published_by_name}` : '未正式发布'
  }

  function getRevisionUpdateTimeMeta(item: ApiCaseRelease) {
    return `创建时间：${item.create_time || '-'}`
  }

  function getRevisionPopoverKey(item: ApiCaseRelease) {
    return `revision-${item.id}`
  }

  function getRevisionPopoverItems(item: ApiCaseRelease) {
    return [
      { label: '状态', value: revisionStatus(item).text },
      { label: '版本 ID', value: item.id },
      { label: '正式版本号', value: item.version_no ?? '-' },
      { label: '发布人', value: item.published_by_name || '-' },
      { label: '创建时间', value: item.create_time || '-' },
    ]
  }

  async function selectPreferredRevision() {
    await refresh()
    const current = revisions.value.find((item) => item.status === 'published')
    if (prepublishedRevision.value) await selectRevision(prepublishedRevision.value)
    else if (current) await selectRevision(current)
    else selectCurrent()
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

  function invalidateContext() {
    contextVersion++
    deleteConfirmation?.close()
    deleteConfirmation = null
    listToken++
    selectionToken++
    loading.value = false
    selectingVersion.value = false
    compareDrawerVisible.value = false
    resultHistoryVisible.value = false
    activePopoverKey.value = ''
    clearVersionPopoverTimer()
    clearVersionPopoverCloseTimer()
  }
  watch(
    () => props.caseId,
    () => {
      invalidateContext()
      revisions.value = []
      selectedKey.value = 'current'
      void refresh()
    }
  )
  onDeactivated(() => {
    panelActive.value = false
    invalidateContext()
  })
  onActivated(() => {
    panelActive.value = true
  })
  onMounted(refresh)
  onBeforeUnmount(() => {
    invalidateContext()
    clearVersionPopoverTimer()
    clearVersionPopoverCloseTimer()
  })
  defineExpose({ refresh, selectPreferredRevision, openResultHistoryDrawer })
</script>

<style scoped>
  .case-version-sidebar {
    display: flex;
    height: 100%;
    min-height: 0;
    overflow: hidden;
    flex-direction: column;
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
  .case-version-sidebar-actions {
    display: flex;
    flex-shrink: 0;
    flex-direction: column;
    gap: 8px;
    padding: 10px;
    border-top: 1px solid var(--m-border);
    background: var(--m-surface);
  }
  .prepublication-waiting {
    padding: 6px 8px;
    border-radius: var(--m-radius-sm);
    background: var(--m-surface-soft);
    color: var(--m-muted);
    font-size: 12px;
    line-height: 18px;
    text-align: center;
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
