<template>
  <a-card :bordered="isBordered" class="mango-table-mango-footer-container">
    <div :class="[innerPosition]" class="mango-table-footer__inner">
      <a-pagination
        v-model:current="pagination.page"
        v-model:page-size="pagination.pageSize"
        :page-size-options="pagination.pageSizes"
        :show-page-size="pagination.showSizePicker"
        :total="pagination?.pageCount || 0"
        :base-size="compactPages ? 4 : 6"
        :buffer-size="compactPages ? 1 : 2"
        show-total
        size="small"
        @change="onChange"
        @page-size-change="onPageSizeChange"
      />
      <a-button
        v-if="showRefresh"
        class="mango-table-footer__refresh"
        shape="circle"
        size="small"
        type="primary"
        @click="refresh"
      >
        <template #icon>
          <IconLoop class="mango-table-footer__refresh-icon" />
        </template>
      </a-button>
    </div>
  </a-card>
</template>

<script lang="ts">
  import { computed, defineComponent, toRef, PropType, type Ref } from 'vue'

  interface TableFooterPagination {
    page: number
    pageSize: number
    pageSizes?: unknown[]
    showSizePicker?: boolean
    pageCount?: number
    onChange: () => void
  }

  export default defineComponent({
    name: 'TableFooter',
    props: {
      compactPages: {
        type: Boolean,
        default: false,
      },
      pagination: {
        type: Object,
        default: () => ({}),
        require: true,
      },
      showRefresh: {
        type: Boolean,
        default: true,
      },
      bordered: {
        type: Boolean,
        default: false,
      },
      position: {
        type: String as PropType<'start' | 'center' | 'end'>,
        default: 'end',
      },
    },
    setup(props) {
      const pagination = toRef(props, 'pagination') as Ref<TableFooterPagination>
      const isBordered = computed(() => props.bordered)
      const innerPosition = computed(() => {
        return 'justify-' + props.position
      })

      function onChange(page: number) {
        pagination.value.page = page
        pagination.value.onChange()
      }

      function onPageSizeChange(pageSize: number) {
        pagination.value.page = 1
        pagination.value.pageSize = pageSize
        pagination.value.onChange()
      }

      function refresh() {
        pagination.value.onChange()
      }

      return {
        isBordered,
        innerPosition,
        onChange,
        onPageSizeChange,
        refresh,
      }
    },
  })
</script>
<style lang="less" scoped>
  :deep(.arco-pagination-item-active) {
    color: var(--m-on-primary);
  }

  :deep(.arco-pagination-item-active:hover) {
    color: var(--m-on-primary);
  }

  .mango-table-mango-footer-container {
    height: 45px;
    display: flex;
    flex-direction: row;
    align-items: center;
    justify-content: center;
    color: var(--m-text-2);
    background: var(--m-surface);
    box-shadow: none;
  }

  :deep(.arco-card-body) {
    width: 100%;
    padding: 0;
  }

  .mango-table-footer__inner {
    display: flex;
    align-items: center;
    width: 100%;
    min-width: 0;
    box-sizing: border-box;
    padding-right: var(--m-page-gap);
  }

  .mango-table-footer__refresh {
    flex: none;
    margin-left: 10px;
  }

  .mango-table-footer__refresh-icon {
    font-size: 14px;
  }
</style>
