import { reactive, Ref, ref, shallowReactive } from 'vue'

import { TableFooterType, TableHeaderType } from '@/types/components'
import { TableColumnData } from '@arco-design/web-vue/es/table/interface'

type TableColumnPops = TableColumnData & { key: string | number }

interface Table<Row extends object> {
  dataList: Row[]
  bordered: Ref<boolean>
  striped: Ref<boolean>
  tableLoading: Ref<boolean>
  tableHeaderRef: Ref<TableHeaderType | null>
  tableFooterRef: Ref<TableFooterType | null>
  tableHeight: Ref<number>
  handleSuccess: (res: { data?: Row[] }) => Promise<Row[]>
  useTableColumn: (columns: TableColumnPops[], options: TableColumnPops) => TableColumnPops[]
  indexColumn: {
    title: string
    key: string
    width: number
    dataIndex: string
  }
}

export const useTable = function <Row extends object = Record<string, unknown>>(): Table<Row> {
  const dataList = shallowReactive<Row[]>([])
  const tableHeaderRef = ref<TableHeaderType | null>(null)
  const tableFooterRef = ref<TableFooterType | null>(null)
  const tableHeight = ref(200)
  const bordered = ref(false)
  const striped = ref(false)
  const tableLoading = ref(true)
  const handleSuccess = ({ data = [] }: { data?: Row[] }): Promise<Row[]> => {
    tableLoading.value = false
    dataList.length = 0
    dataList.push(...data)
    return Promise.resolve(data)
  }
  return {
    dataList,
    tableHeaderRef,
    tableFooterRef,
    tableHeight,
    bordered,
    striped,
    tableLoading,
    handleSuccess,
    useTableColumn,
    indexColumn: useTableIndexColumn(),
  }
}

export const useRowKey = function (propName: string) {
  return propName
}

export const useRowSelection = function () {
  const type = ref('checkbox')
  const showCheckedAll = ref(true)
  const selectedRowKeys = ref<Array<string>>([])
  const onSelectionChange = (tempSelectRows: Array<string>) => {
    selectedRowKeys.value = tempSelectRows
  }
  return {
    type,
    showCheckedAll,
    selectedRowKeys,
    onSelectionChange,
  }
}

export const useTableColumn = function (
  columns: TableColumnPops[],
  options: TableColumnPops = { dataIndex: '', key: '', align: 'center' }
): TableColumnPops[] {
  return columns.map((it) => {
    return {
      ...options,
      ...it,
    }
  })
}

export const useTableIndexColumn = function () {
  return {
    title: 'ID',
    key: 'index',
    width: 100,
    dataIndex: 'index',
    align: 'center',
  }
}

type PaginationLoadingTarget = Ref<boolean> | (() => Ref<boolean>)

export const usePagination = function (
  callback: () => unknown,
  loadingTarget: PaginationLoadingTarget
) {
  function startLoading() {
    const loading = typeof loadingTarget === 'function' ? loadingTarget() : loadingTarget
    if (loading) {
      loading.value = true
    }
  }

  function onChange() {
    startLoading()
    return callback()
  }

  const paginationInfo = reactive({
    page: 1,
    pageSize: 20,
    showSizePicker: true,
    pageCount: 0,
    pageSizes: [10, 20, 50, 100],
    onChange,
    setTotalSize(totalSize: number) {
      paginationInfo.pageCount = totalSize || 0
    },
  })
  return paginationInfo
}
