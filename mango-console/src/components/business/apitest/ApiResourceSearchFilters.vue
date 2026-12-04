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
      <MangoSearchSelect
        v-else-if="selectOptions(item)"
        v-model="item.value"
        :options="selectOptions(item)"
        :loading="item.key === 'update_user' && usersLoading"
        :placeholder="item.placeholder"
        :multiple="item.multiple || item.key === 'test_envs'"
        :max-tag-count="item.multiple || item.key === 'test_envs' ? 1 : undefined"
        allow-clear
        allow-search
        @change="emit('search')"
      />
    </a-form-item>
  </a-form>
</template>

<script lang="ts" setup>
  import MangoSearchSelect from '@/components/forms/MangoSearchSelect.vue'
  import type { FormItem, SelectOptionItem } from '@/types/components'

  type SearchFilterItem = FormItem

  interface ApiResourceEnumStore {
    api_public_type?: Array<SelectOptionItem>
    environment_type?: Array<SelectOptionItem>
    api_auth_type?: Array<SelectOptionItem>
    api_auth_refresh_mode?: Array<SelectOptionItem>
    api_auth_refresh_status?: Array<SelectOptionItem>
    api_client?: Array<SelectOptionItem>
  }

  const props = defineProps<{
    items: SearchFilterItem[]
    enumStore: ApiResourceEnumStore
    userList: Array<SelectOptionItem>
    usersLoading?: boolean
    environmentOptions?: Array<SelectOptionItem>
    optionOverrides?: Record<string, Array<SelectOptionItem>>
  }>()
  const emit = defineEmits(['search', 'reset'])

  function selectOptions(item: { key: string; optionItems?: Array<SelectOptionItem> }) {
    const options: Record<string, Array<SelectOptionItem>> = {
      type: props.enumStore.api_public_type,
      test_envs: props.environmentOptions || [],
      test_env: props.enumStore.environment_type,
      auth_type: props.enumStore.api_auth_type,
      refresh_mode: props.enumStore.api_auth_refresh_mode,
      last_refresh_status: props.enumStore.api_auth_refresh_status,
      project_product__api_client_type: props.enumStore.api_client,
      update_user: props.userList,
    }
    return props.optionOverrides?.[item.key] ?? options[item.key] ?? item.optionItems
  }
</script>
