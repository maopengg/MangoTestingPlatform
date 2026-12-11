<template>
  <a-modal
    modal-class="mango-simple-form-modal"
    v-model:visible="visible"
    :title="editingId === null ? '新增执行编排' : '编辑执行编排'"
    :width="560"
    :on-before-ok="save"
    :closable="!saving"
    :mask-closable="!saving"
    :cancel-button-props="{ disabled: saving }"
    @cancel="close"
  >
    <a-form auto-label-width class="mango-simple-form" :model="draft" layout="horizontal" :disabled="saving">
      <a-form-item class="mango-simple-form-item mango-form-item__require" label="项目/产品">
        <ProjectProductSelect
          v-model="selectedProductId"
          :same-project-as-product-id="projectProductId"
          :allow-clear="false"
          @change="changeProduct"
        />
      </a-form-item>
      <a-form-item class="mango-simple-form-item"
        v-for="item of formItems"
        :key="item.key"
        v-show="!item.hidden"
        :class="[item.required ? 'mango-form-item__require' : 'mango-form-item__no_require']"
        :label="item.label"
      >
        <template v-if="item.type === 'input'">
          <a-input v-model="item.value" :placeholder="item.placeholder" />
        </template>
        <template v-else-if="item.type === 'cascader' && item.key === 'module'">
          <ProductModuleSelect
            v-model="item.value"
            :project-product-id="selectedProductId"
            :auto-clear="false"
            :placeholder="item.placeholder"
            @change="getModuleApi"
          />
        </template>
        <template v-else-if="item.type === 'select' && item.key === 'api_info'">
          <a-select
            v-model="item.value"
            :options="apiOptions"
            :loading="optionsLoading"
            :placeholder="item.placeholder"
            allow-clear
            allow-search
            @change="loadApiInfoRevisions"
          />
        </template>
        <template v-else-if="item.type === 'select' && item.key === 'api_info_release'">
          <a-select
            v-model="item.value"
            :options="revisionOptions"
            :placeholder="item.placeholder"
            allow-clear
          />
        </template>
      </a-form-item>
      <ApiCaseStepTimingFields v-model="draft.is_recovery" />
    </a-form>
  </a-modal>
</template>
<script setup lang="ts">
  import type { ApiOption } from '@/api/option-response'
  import { onBeforeUnmount, onDeactivated, reactive, ref, watch } from 'vue'
  import { Message } from '@arco-design/web-vue'
  import ProductModuleSelect from '@/components/business/navigation/ProductModuleSelect.vue'
  import ProjectProductSelect from '@/components/business/navigation/ProjectProductSelect.vue'
  import { getFormItems } from '@/utils/forms/values'
  import { getApiInfoName, getApiInfoOptions, type ApiInfoNameOption } from '@/api/apitest/info'
  import { reportLoadError } from '@/utils/request/load-error'
  import { postApiCaseDetailed, putApiCaseDetailed } from '@/api/apitest/case-detailed'
  import type { ApiCaseStep } from '../types'
  import { createStepFormItems } from '../config'
  import ApiCaseStepTimingFields from './ApiCaseStepTimingFields.vue'
  import { useApiCaseDraftWrite } from '../composables/useApiCaseAutoSave'
  const writeDraft = useApiCaseDraftWrite()
  const props = defineProps<{
    caseId: string | number
    projectProductId: string | number
    editLocked: boolean
    stepCount: number
  }>()
  const emit = defineEmits<{ (event: 'saved'): void }>()
  const visible = ref(false),
    editingId = ref<string | number | null>(null),
    saving = ref(false),
    optionsLoading = ref(false)
  const selectedProductId = ref<string | number | null>(null)
  const draft = reactive<{
    module: string | number | null
    api_info: string | number | null
    api_info_release: string | number | null
    is_recovery: boolean
  }>({ module: null, api_info: null, api_info_release: null, is_recovery: false })
  const formItems = createStepFormItems()
  for (const item of formItems) {
    const key = item.key as keyof typeof draft
    Object.defineProperty(item, 'value', {
      enumerable: true,
      get: () => draft[key],
      set: (value) => Object.assign(draft, { [key]: value }),
    })
  }
  const apiOptions = ref<ApiInfoNameOption[]>([])
  const revisionOptions = ref<ApiOption[]>([])
  let optionRequest = 0,
    session = 0
  let executionConfig: Record<string, unknown> = {}
  function close() {
    session++
    optionRequest++
    visible.value = false
    optionsLoading.value = false
  }
  function open(step?: ApiCaseStep) {
    if (saving.value || props.editLocked) return
    close()
    editingId.value = step?.id ?? null
    executionConfig = { ...step?.execution_config }
    const product = step?.api_info.project_product
    selectedProductId.value = (typeof product === 'object' ? product?.id : product) ?? props.projectProductId
    const module = step?.api_info.module
    const moduleId = typeof module === 'object' ? module?.id ?? null : module ?? null
    Object.assign(draft, {
      module: moduleId,
      api_info: step?.api_info.id ?? null,
      api_info_release: step?.api_info_release ?? null,
      is_recovery: Boolean(step?.execution_config?.is_recovery),
    })
    apiOptions.value = step
      ? [{ value: step.api_info.id, label: step.api_info.name || '' }]
      : []
    revisionOptions.value = step?.api_info_release
      ? [{ value: step.api_info_release, label: '当前绑定版本' }]
      : []
    visible.value = true
    getModuleApi(moduleId, true)
  }
  function getModuleApi(moduleId: string | number | null | undefined, preserveSelection = false) {
    const apiInfoItem = formItems.find((item) => item.key === 'api_info')
    const revisionItem = formItems.find((item) => item.key === 'api_info_release')
    const selectedOptions = preserveSelection ? [...apiOptions.value] : []
    if (!preserveSelection) {
      revisionOptions.value = []
      if (apiInfoItem) apiInfoItem.value = ''
      if (revisionItem) revisionItem.value = ''
      apiOptions.value = []
    }
    const token = ++optionRequest
    const productId = selectedProductId.value
    if (productId === null || productId === '') {
      optionsLoading.value = false
      return
    }
    const isCurrent = () => token === optionRequest && visible.value
    optionsLoading.value = true
    const request = moduleId
      ? getApiInfoName(moduleId)
      : getApiInfoOptions(productId, isCurrent).then((items) => ({
          data: items.map((item) => ({
            value: item.id,
            label: `${item.name}（${item.published_release_id ? `已发布 ${item.published_version_label || ''}`.trim() : '未发布'}）`,
            published_release_id: item.published_release_id,
            published_version_label: item.published_version_label,
          })),
        }))
    request
      .then((response) => {
        if (isCurrent()) {
          const options: typeof apiOptions.value = response.data || []
          apiOptions.value = [
            ...options,
            ...selectedOptions.filter(
              (selected) => !options.some((option) => String(option.value) === String(selected.value))
            ),
          ]
        }
      })
      .catch((error) => {
        if (isCurrent()) reportLoadError(error, '接口列表加载失败，请重试')
      })
      .finally(() => {
        if (token === optionRequest) optionsLoading.value = false
      })
  }

  function changeProduct(value: string | number | Array<string | number>) {
    selectedProductId.value = Array.isArray(value) ? value.at(-1) ?? null : value
    draft.module = null
    getModuleApi('', false)
  }

  function loadApiInfoRevisions(apiInfoId: number | string) {
    const revisionItem = formItems.find((item) => item.key === 'api_info_release')
    revisionOptions.value = []
    if (revisionItem) revisionItem.value = ''
    if (!apiInfoId) return
    const selectedApi = apiOptions.value.find(item => String(item.value) === String(apiInfoId))
    if (!selectedApi?.published_release_id) {
      Message.warning('该接口未发布，不能添加到 Case')
      return
    }
    revisionOptions.value = [
      {
        value: selectedApi.published_release_id,
        label: selectedApi.published_version_label || '当前发布版本',
      },
    ]
    if (revisionItem) revisionItem.value = selectedApi.published_release_id
  }

  async function save(): Promise<boolean> {
    if (saving.value || props.editLocked || !props.caseId || !visible.value) return false
    if (!formItems.every((item) => !item.validator || item.validator())) return false
    const token = session,
      caseId = props.caseId,
      id = editingId.value
    const payload = {
      ...getFormItems(formItems),
      case: caseId,
      case_sort: props.stepCount,
      execution_config: { ...executionConfig, is_recovery: draft.is_recovery },
    }
    saving.value = true
    try {
      const response = await writeDraft(version =>
        id === null
          ? postApiCaseDetailed({ ...payload, ...version }, caseId)
          : putApiCaseDetailed(
              {
                ...version,
                id,
                api_info: draft.api_info!,
                api_info_release: draft.api_info_release!,
                execution_config: payload.execution_config,
              },
              caseId
            ))
      if (token !== session) return false
      Message.success(response.msg)
      emit('saved')
      close()
      return true
    } catch {
      return false
    } finally {
      saving.value = false
    }
  }
  watch(() => [props.caseId, props.projectProductId, props.editLocked], close)
  onBeforeUnmount(close)
  onDeactivated(close)
  defineExpose({ open, close })
</script>
