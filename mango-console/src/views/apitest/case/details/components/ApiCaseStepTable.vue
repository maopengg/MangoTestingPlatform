<template>
  <a-table
    class="mango-api-case-step-table"
    :bordered="false"
    :columns="columns"
    :data="data"
    :loading="loading"
    :draggable="editLocked || executionActive ? undefined : { type: 'handle', width: 40 }"
    :pagination="false"
    :scroll="{ x: 760, y: '100%' }"
    :row-class="(record) => rowClass(record as ApiCaseStep)"
    @change="(data) => $emit('reorder', data as ApiCaseStep[])"
    @row-click="(record) => $emit('select', record as ApiCaseStep)"
  >
    <template #columns>
      <a-table-column
        v-for="item of columns"
        :key="item.key || item.dataIndex"
        :align="item.align"
        :data-index="item.dataIndex"
        :ellipsis="item.ellipsis"
        :fixed="item.fixed"
        :resizable="item.resizable"
        :title="item.title"
        :tooltip="item.tooltip"
        :width="item.width"
      >
        <template v-if="item.dataIndex === 'api_name'" #cell="{ record }">
          <a-space size="mini">
            <span>{{ record.api_info.name }}</span>
            <a-tag v-if="record.execution_config?.is_recovery" size="small">恢复</a-tag>
            <a-tag v-if="record.api_info_snapshot_source_missing" color="orange" size="small">
              历史快照·原接口已删除
            </a-tag>
          </a-space>
        </template>
        <template v-else-if="item.dataIndex === 'name'" #cell="{ record }">
          <a-tag>{{ record.name }}</a-tag>
        </template>
        <template v-else-if="item.dataIndex === 'status'" #cell="{ record }">
          <a-tag :color="statusColor(record)" size="small">{{ statusText(record) }}</a-tag>
        </template>
        <template v-else-if="item.dataIndex === 'actions'" #cell="{ record }">
          <MangoTableActions :actions="rowActions(record)" />
        </template>
      </a-table-column>
    </template>
  </a-table>
</template>

<script setup lang="ts">
  import type { TableColumnData } from '@arco-design/web-vue'
  import type { ApiCaseStep } from '../types'
  import MangoTableActions from '@/components/table/MangoTableActions.vue'

  const props = defineProps<{
    columns: TableColumnData[]
    data: ApiCaseStep[]
    loading: boolean
    selectedStepId?: string | number | null
    debugRunningStepId?: string | number | null
    editLocked: boolean
    executionActive: boolean
    statusText: (record: ApiCaseStep) => string
    statusColor: (record: ApiCaseStep) => string
    getApiInfoId: (record: ApiCaseStep) => string | number
  }>()

  const emit = defineEmits<{
    (event: 'reorder', value: ApiCaseStep[]): void
    (event: 'select', value: ApiCaseStep): void
    (event: 'debug', value: ApiCaseStep): void
    (event: 'refresh', value: number): void
    (event: 'api-info', value: ApiCaseStep): void
    (event: 'delete', value: ApiCaseStep): void
    (event: 'edit', value: ApiCaseStep): void
  }>()

  function rowActions(record: ApiCaseStep) {
    return [
      {
        label: '编辑',
        disabled: props.editLocked || props.executionActive,
        onClick: () => emit('edit', record),
      },
      {
        label: '调试',
        loading: String(props.debugRunningStepId) === String(record.id),
        disabled: props.editLocked || props.executionActive,
        onClick: () => emit('debug', record),
      },
      {
        label: '同步',
        disabled: props.editLocked,
        onClick: () => emit('refresh', record.id as number),
      },
      {
        label: '接口详情',
        disabled: !props.getApiInfoId(record),
        onClick: () => emit('api-info', record),
      },
      {
        label: '删除',
        danger: true,
        disabled: props.editLocked,
        onClick: () => emit('delete', record),
      },
    ]
  }

  function rowClass(record: ApiCaseStep) {
    if (props.selectedStepId === null || props.selectedStepId === undefined) return ''
    return String(record?.id ?? '') === String(props.selectedStepId ?? '')
      ? 'mango-api-case-step-row--selected'
      : ''
  }
</script>

<style scoped>
  .mango-api-case-step-table { height: 100%; min-height: 0; }
  :deep(.arco-table-body) { overscroll-behavior: contain; }

  :deep(.arco-table-tr) {
    cursor: pointer;
  }

  :deep(.mango-api-case-step-row--selected .arco-table-td) {
    background: color-mix(in srgb, var(--m-warning) 12%, var(--m-surface)) !important;
  }

  :deep(.mango-api-case-step-row--selected .arco-table-td:first-child) {
    box-shadow: inset 3px 0 0 var(--m-warning);
  }
</style>
