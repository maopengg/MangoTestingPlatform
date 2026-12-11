<template>
  <a-modal
    v-model:visible="visible"
    :title="title"
    modal-class="mango-simple-form-modal"
    :width="560"
    :on-before-ok="save"
    :closable="!saving"
    :mask-closable="!saving"
    :cancel-button-props="{ disabled: saving }"
    @cancel="close"
  >
    <a-form auto-label-width class="mango-simple-form" :model="draft" layout="horizontal">
      <a-form-item class="mango-simple-form-item"
        v-for="item of displayedFormItems"
        :key="item.key"
        :class="[item.required ? 'mango-form-item__require' : 'mango-form-item__no_require']"
        :label="item.label"
      >
        <div v-if="item.key === 'error_retry' && retryInterval" class="mango-scenario-retry-fields">
          <label class="mango-scenario-retry-fields__group">
            <span>允许重试</span>
            <a-input v-model="item.value" aria-label="允许重试次数" inputmode="numeric" />
            <span>次，</span>
          </label>
          <label class="mango-scenario-retry-fields__group">
            <span>每次间隔</span>
            <a-input v-model="retryInterval.value" aria-label="每次重试间隔（秒）" inputmode="numeric" />
            <span>秒</span>
          </label>
        </div>
        <template v-else-if="item.type === 'input'">
          <a-input v-model="item.value" :placeholder="item.placeholder" />
        </template>
        <template v-else-if="item.type === 'switch'">
          <div class="scenario-allow-failure-control">
            <a-switch v-model="item.value" />
            <span class="scenario-allow-failure-control__hint">{{ item.placeholder }}</span>
          </div>
        </template>
      </a-form-item>
    </a-form>
  </a-modal>
</template>
<script setup lang="ts">
  import { computed, onBeforeUnmount, onDeactivated, reactive, ref, watch } from 'vue'
  import { Message } from '@arco-design/web-vue'
  import { getFormItems } from '@/utils/forms/values'
  import {
    postApiCaseDetailedParameter,
    postApiCaseDetailedParameterCopy,
    putApiCaseDetailedParameter,
  } from '@/api/apitest/case-detailed-parameter'
  import { createScenarioFormItems } from '../config'
  import { scenarioFormValues, scenarioSubmitPayload } from '../scenario-form'
  import type { ApiCaseStep, ApiCaseScenario, ScenarioEditorMode } from '../types'
  import { useApiCaseDraftWrite } from '../composables/useApiCaseAutoSave'
  const writeDraft = useApiCaseDraftWrite()
  const props = defineProps<{ caseId: string | number; editLocked: boolean }>()
  const emit = defineEmits<{ (event: 'saved', stepId: string | number): void }>()
  const visible = ref(false)
  const saving = ref(false)
  const mode = ref<ScenarioEditorMode>('create')
  const selectedStep = ref<ApiCaseStep | null>(null)
  const editingId = ref<number | null>(null)
  const draft = reactive(scenarioFormValues())
  const formParameterItems = createScenarioFormItems()
  const retryInterval = formParameterItems.find(item => item.key === 'retry_interval')
  const displayedFormItems = formParameterItems.filter(item => item !== retryInterval)
  for (const item of formParameterItems) {
    const key = item.key as keyof typeof draft
    Object.defineProperty(item, 'value', {
      enumerable: true,
      get: () => draft[key],
      set: (value) => Object.assign(draft, { [key]: value }),
    })
  }
  const title = computed(() =>
    mode.value === 'copy'
      ? '复制接口场景'
      : mode.value === 'edit'
      ? '编辑接口场景名称'
      : '增加接口场景'
  )
  let session = 0
  function close() {
    session++
    visible.value = false
  }
  function open(
    step: ApiCaseStep,
    action: ScenarioEditorMode = 'create',
    scenario?: ApiCaseScenario
  ) {
    if (saving.value || props.editLocked || !step?.api_info) return
    session++
    mode.value = action
    selectedStep.value = step
    editingId.value = scenario ? Number(scenario.id) : null
    Object.assign(draft, scenarioFormValues(scenario))
    visible.value = true
  }
  async function save(): Promise<boolean> {
    const step = selectedStep.value
    if (saving.value || props.editLocked || !visible.value || !step) return false
    if (
      !formParameterItems
        .every((item) => !item.validator || item.validator())
    )
      return false
    if (mode.value !== 'create' && editingId.value === null) return false
    const token = session
    const payload = scenarioSubmitPayload(
      getFormItems(formParameterItems),
      step,
      mode.value,
      editingId.value
    )
    saving.value = true
    try {
      const response = await writeDraft(version => mode.value === 'copy'
        ? postApiCaseDetailedParameterCopy({ ...payload, ...version, id: Number(editingId.value) })
        : mode.value === 'create'
        ? postApiCaseDetailedParameter({ ...payload, ...version })
        : putApiCaseDetailedParameter({ ...payload, ...version }))
      if (token !== session) return false
      Message.success(response.msg)
      emit('saved', step.id)
      close()
      return true
    } catch {
      return false
    } finally {
      saving.value = false
    }
  }
  watch(() => [props.caseId, props.editLocked], close)
  onBeforeUnmount(close)
  onDeactivated(close)
  defineExpose({ open, close })
</script>

<style scoped>
  .mango-scenario-retry-fields {
    display: flex;
    flex-wrap: wrap;
    column-gap: 4px;
    row-gap: 8px;
  }

  .mango-scenario-retry-fields__group {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    white-space: nowrap;
  }

  .mango-scenario-retry-fields__group :deep(.arco-input-wrapper) {
    inline-size: 64px;
  }

  .scenario-allow-failure-control {
    display: flex;
    align-items: center;
    gap: 8px;
  }

  .scenario-allow-failure-control__hint {
    color: var(--m-warning);
  }
</style>
