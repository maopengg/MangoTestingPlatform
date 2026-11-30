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
  }>()
  const emit = defineEmits(['search', 'reset'])
  function optionsFor(item: FormItem) {
    return resolveSearchFilterOptions(item, props.userList, props.enumStore, enumKeys, [
      'update_user',
    ])
  }
</script>
