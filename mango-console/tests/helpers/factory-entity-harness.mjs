import path from 'node:path'
import * as vue from 'vue'
import { harness } from './case-details-harness.mjs'
export const base = path.resolve('src/views/data-factory/entity')
export const alias = (id = 1, extra = {}) => ({
  id,
  name: `Alias ${id}`,
  source_category: 0,
  db_type: 0,
  description: '',
  status: 1,
  project_product: { id: 10 },
  ...extra,
})
export const connection = (id = 1, extra = {}) => ({
  id,
  db_type: 0,
  source_category: 0,
  host: 'db.example.com',
  port: 3306,
  display_name: `Source ${id}`,
  ...extra,
})
export const binding = (id = 1, extra = {}) => ({
  id,
  environment: 0,
  data_source: connection(),
  database_name: 'example',
  schema_name: '',
  redis_db: null,
  db_c_status: 1,
  db_rud_status: 0,
  ...extra,
})
export function setupEntity(name, bindings, api = {}, props = {}, filename) {
  const lifecycle = {},
    route = vue.reactive({
      path: '/data-factory/entity/index',
      query: { id: '10', name: 'Product' },
    }),
    user = vue.reactive({ token: 'fixture-session', roleId: 1, selected_environment: 0 }),
    notices = [],
    confirmations = []
  const enums = {
    colors: {},
    data_source_category: [
      { value: 0, label: 'DB' },
      { value: 1, label: 'Cache' },
      { value: 2, label: 'Search' },
    ],
    data_source_type: [
      { value: 0, label: 'MySQL' },
      { value: 1, label: 'PostgreSQL' },
      { value: 2, label: 'SQLite' },
      { value: 10, label: 'Redis' },
      { value: 20, label: 'Elasticsearch' },
    ],
    data_source_type_category: { 0: 0, 1: 0, 2: 0, 10: 1, 20: 2 },
    environment_type: [
      { value: 0, label: 'Test' },
      { value: 1, label: 'Stage' },
      { value: 2, label: 'Production' },
    ],
    getEnum: async () => {},
  }
  const state = harness(name, bindings, {
    base,
    api,
    props,
    filename,
    modules: {
      vue: {
        ...vue,
        onMounted: (fn) => (lifecycle.mount = fn),
        onActivated: (fn) => (lifecycle.activate = fn),
        onDeactivated: (fn) => (lifecycle.deactivate = fn),
        onBeforeUnmount: (fn) => (lifecycle.unmount = fn),
      },
      'vue-router': { useRoute: () => route },
      '@/store/modules/user': { default: () => user },
      '@/store/modules/get-enum': { useEnum: () => enums },
      '@/hooks/table/table': {
        useTableIndexColumn: () => ({ key: 'index' }),
        useTableColumn: (columns) => columns,
        usePagination: (callback, loading) =>
          vue.reactive({
            page: 1,
            pageSize: 20,
            pageCount: 0,
            setTotalSize(total) {
              this.pageCount = total
            },
            onChange() {
              loading.value = true
              return callback()
            },
          }),
      },
      '@arco-design/web-vue': {
        Message: {
          success: (m) => notices.push(m),
          error: (m) => notices.push(m),
          warning: (m) => notices.push(m),
        },
        Modal: {
          confirm: (config) => {
            const dialog = {
              config,
              closed: false,
              close() {
                this.closed = true
                config.onClose?.()
              },
            }
            confirmations.push(dialog)
            return dialog
          },
        },
      },
    },
  })
  return {
    ...state,
    close: state.exposed?.close ?? state.close,
    lifecycle,
    route,
    user,
    notices,
    confirmations,
    enums,
    dispose() {
      lifecycle.unmount?.()
      state.close()
    },
  }
}

export const entity = (id = 1, extra = {}) => ({
  id,
  name: `Entity ${id}`,
  project_product: { id: 10, name: 'Product' },
  module: { id: 20, name: 'Module' },
  datasource_alias: { id: 30, name: 'Database' },
  table_name: 'records',
  schema_name: 'public',
  primary_key: 'id',
  unique_key: '',
  cleanup_order: 0,
  status: 1,
  ...extra,
})
export const field = (name = 'id', extra = {}) => ({
  name,
  label: name,
  db_type: 'integer',
  platform_type: 'integer',
  nullable: false,
  primary_key: true,
  autoincrement: true,
  generator_type: 1,
  generator_config: { value: '1' },
  enum_values: [],
  sort: 0,
  ...extra,
})
