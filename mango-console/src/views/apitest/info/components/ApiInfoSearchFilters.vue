<template>
  <a-form :model="{}" layout="inline" @keyup.enter="emit('search')">
    <a-form-item v-for="item of items" :key="item.key" :label="item.label">
      <a-input
        v-if="item.type === 'input'"
        v-model="item.value"
        :placeholder="item.placeholder"
        allow-clear
        @blur="emit('search')"
        @clear="emit('search')"
      />
      <ProductModuleSelect
        v-else-if="item.key === 'module'"
        v-model="item.value"
        :project-product-id="projectProductId"
        :placeholder="item.placeholder"
        :auto-clear="false"
        @change="emit('search')"
      />
      <MangoSearchSelect
        v-else-if="item.type === 'select'"
        v-model="item.value"
        :multiple="item.multiple"
        :max-tag-count="item.multiple ? 1 : undefined"
        :options="optionsFor(item)"
        :loading="item.key === 'update_user' && usersLoading"
        :placeholder="item.placeholder"
        allow-clear
        allow-search
        @change="emit('search')"
      />
    </a-form-item>
    <a-form-item label="绑定Case数">
      <div class="mango-api-info-count-range mango-table-filter-range">
        <a-input-number
          :model-value="caseCountMin"
          :min="0"
          :max="caseCountMax"
          :precision="0"
          :hide-button="true"
          placeholder="最少"
          aria-label="绑定 Case 数最小值"
          allow-clear
          @update:model-value="emit('update:caseCountMin', $event)"
          @change="emit('search')"
        />
        <span aria-hidden="true">—</span>
        <a-input-number
          :model-value="caseCountMax"
          :min="caseCountMin ?? 0"
          :precision="0"
          :hide-button="true"
          placeholder="最多"
          aria-label="绑定 Case 数最大值"
          allow-clear
          @update:model-value="emit('update:caseCountMax', $event)"
          @change="emit('search')"
        />
      </div>
    </a-form-item>
  </a-form>
</template>
<script lang="ts" setup>
  import MangoSearchSelect from '@/components/forms/MangoSearchSelect.vue'
  import type { FormItem } from '@/types/components'
  import type { UserOption } from '../types'
  import type { useEnum } from '@/store/modules/get-enum'
  import ProductModuleSelect from '@/components/business/navigation/ProductModuleSelect.vue'
  import { resolveSearchFilterOptions } from '../../search-filter-options'

  const enumKeys: Record<string, string> = {
    project_product__api_client_type: 'api_client',
    method: 'method',
    status: 'task_status',
  }
  const props = defineProps<{
    items: FormItem[]
    userList: UserOption[]
    usersLoading?: boolean
    enumStore: ReturnType<typeof useEnum>
    projectProductId?: string | number | null
    caseCountMin?: number
    caseCountMax?: number
  }>()
  const emit = defineEmits<{
    (event: 'search' | 'reset'): void
    (event: 'update:caseCountMin' | 'update:caseCountMax', value: number | undefined): void
  }>()
  function optionsFor(item: FormItem) {
    return resolveSearchFilterOptions(item, props.userList, props.enumStore, enumKeys, [
      'update_user',
    ])
  }
</script>
<style scoped lang="less">
  .mango-api-info-count-range {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr);
    align-items: center;
    gap: 4px;
    width: 100%;
    min-width: 0;
    color: var(--m-muted);

    :deep(.arco-input-number) {
      width: 100%;
      min-width: 0;
    }
  }
</style>
