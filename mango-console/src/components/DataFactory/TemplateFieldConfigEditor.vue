<template>
  <div
    class="mango-field-config-table-region"
    :style="{ height: scaleDensityLength(tableScrollY) }"
  >
    <a-table
      :columns="columns"
      :data="rows"
      :loading="loading"
      :pagination="false"
      :row-key="'name'"
      :scroll="{ x: 1670, y: '100%' }"
      class="mango-native-scroll-table"
      size="small"
    >
      <template #columns>
        <a-table-column
          v-for="item of columns"
          :key="item.key"
          :data-index="item.key"
          :ellipsis="item.ellipsis"
          :tooltip="item.tooltip"
          :title="item.title"
          :width="item.width"
        >
          <template v-if="item.key === 'default_generator_type'" #cell="{ record }">
            <a-tag :color="enumStore.colors[record.generator_type]" size="small">
              {{ enumTitle(record.generator_type) }}
            </a-tag>
          </template>
          <template v-else-if="item.key === 'override_generator_type'" #cell="{ record }">
            <a-select
              :model-value="getOverrideType(record)"
              :options="getOverrideTypeOptions(record)"

              :disabled="readonly"
              allow-clear
              placeholder="不覆盖"
              @change="(value) => changeOverrideType(record, value)"
              data-testid="qa-components-datafactory-templatefieldconfigeditor-select-不覆盖"
            />
          </template>
          <template v-else-if="item.key === 'override_config'" #cell="{ record }">
            <a-select
              v-if="isEnumConfig(record)"
              :model-value="getEffectiveEnumValue(record)"
              :options="getEnumSelectOptions(record)"
              :disabled="readonly"
              allow-clear
              placeholder="请选择枚举值"
              @change="(value) => changeEnumOverrideValue(record, value)"
              data-testid="qa-components-datafactory-templatefieldconfigeditor-select-请选择枚举值"
            />
            <a-space v-else-if="isDependencyConfig(record)" direction="vertical" fill>
              <a-input
                :model-value="getDependencyEntityDisplay(record)"
                disabled
                placeholder="请先在数据实体字段规则中选择依赖实体"
                data-testid="qa-components-datafactory-templatefieldconfigeditor-input-请先在数据实体字段规则中选择依赖实体"
              />
              <a-select
                :model-value="getDependencyTemplateId(record)"
                :options="getDependencyTemplateOptions(record)"
                :disabled="
                  readonly ||
                  !getDependencyEntityId(record) ||
                  isDependencyTemplateSelectDisabled(record)
                "
                allow-clear
                allow-search
                :placeholder="getDependencyTemplatePlaceholder(record)"
                @popup-visible-change="
                  (visible) => visible && loadDependencyTemplateOptions?.(record)
                "
                @change="(value) => changeDependencyTemplateValue(record, value)"
              />
            </a-space>
            <a-input
              v-else
              :disabled="readonly || isDisabledConfig(record)"
              :model-value="getConfigInputValue(record)"
              :placeholder="getConfigPlaceholder(record)"
              allow-clear
              @input="(value) => changeOverrideConfigValue(record, value)"
            />
          </template>
          <template v-else-if="item.key === 'output_enabled'" #cell="{ record }">
            <a-switch
              :model-value="isOutputEnabled(record)"
              :disabled="readonly"
              @change="(value) => changeOutputEnabled(record, value)"
            />
          </template>
          <template v-else-if="item.key === 'output_key'" #cell="{ record }">
            <a-input
              :disabled="readonly || !isOutputEnabled(record)"
              :model-value="getOutputKey(record)"
              allow-clear
              placeholder="输出名称"
              @input="(value) => changeOutputKey(record, value)"
              data-testid="qa-components-datafactory-templatefieldconfigeditor-input-输出名称"
            />
          </template>
          <template v-else-if="item.key === 'preview_value'" #cell="{ record }">
          {{ getPreviewItem(record)?.display_value || formatPreviewValue(getPreviewItem(record)?.value) }}
          </template>
          <template v-else-if="item.key === 'preview_valid'" #cell="{ record }">
          <a-tag :color="getPreviewItem(record)?.deferred ? 'gray' : getPreviewItem(record)?.valid ? 'green' : 'red'">
            {{ getPreviewItem(record)?.deferred ? '待执行' : getPreviewItem(record)?.valid ? '正常' : '需配置' }}
            </a-tag>
          </template>
          <template v-else-if="item.key === 'preview_message'" #cell="{ record }">
            {{ getPreviewItem(record)?.message || '-' }}
          </template>
        </a-table-column>
      </template>
    </a-table>
  </div>
</template>

<script lang="ts" setup>
  import type {
    DataFactoryFieldOverrideRule,
    DataFactoryFieldOverrides,
    DataFactoryFieldRule,
    DataFactoryOutputConfig,
  } from '@/types/data-factory'
  import type { FactoryPreviewField } from './case-config-editor'
  import { computed } from 'vue'
  import { scaleDensityLength } from '@/hooks/app/useDisplayDensity'
  import { useEnum } from '@/store/modules/get-enum'

  interface EnumOption {
    value: number | string | null
    label: string
  }

  const props = withDefaults(
    defineProps<{
      fields: DataFactoryFieldRule[]
      fieldOverrides: DataFactoryFieldOverrides
      outputConfig: DataFactoryOutputConfig
      generatorOptions: EnumOption[]
      dependencyTemplateOptions?: Record<string, EnumOption[]>
      loadDependencyTemplateOptions?: (row: DataFactoryFieldRule) => void
      previewFields?: FactoryPreviewField[]
      readonly?: boolean
      showConfig?: boolean
      showOutput?: boolean
      showPreview?: boolean
      tableScrollY?: number | string
      loading?: boolean
    }>(),
    {
      dependencyTemplateOptions: () => ({}),
      loadDependencyTemplateOptions: undefined,
      previewFields: () => [],
      readonly: false,
      showConfig: true,
      showOutput: false,
      showPreview: false,
      tableScrollY: 420,
      loading: false,
    }
  )

  const emit = defineEmits<{
    (event: 'update:fieldOverrides', value: DataFactoryFieldOverrides): void
    (event: 'update:outputConfig', value: DataFactoryOutputConfig): void
  }>()

  const GENERATOR_TYPE_SKIP = 0
  const GENERATOR_TYPE_FIXED = 1
  const GENERATOR_TYPE_RANDOM_STRING = 2
  const GENERATOR_TYPE_RANDOM_INTEGER = 3
  const GENERATOR_TYPE_RANDOM_DECIMAL = 4
  const GENERATOR_TYPE_NOW = 5
  const GENERATOR_TYPE_RELATIVE_TIME = 6
  const GENERATOR_TYPE_UUID = 7
  const GENERATOR_TYPE_ENUM = 9
  const GENERATOR_TYPE_DEPENDENCY_FIELD = 11
  const GENERATOR_TYPE_FUNCTION = 13
  const REMOVED_GENERATOR_TYPES = [8, 10, 12]
  const GENERATOR_TYPE_ORDER = [
    GENERATOR_TYPE_SKIP,
    GENERATOR_TYPE_FIXED,
    GENERATOR_TYPE_FUNCTION,
    GENERATOR_TYPE_RANDOM_STRING,
    GENERATOR_TYPE_RANDOM_INTEGER,
    GENERATOR_TYPE_RANDOM_DECIMAL,
    GENERATOR_TYPE_NOW,
    GENERATOR_TYPE_RELATIVE_TIME,
    GENERATOR_TYPE_UUID,
    GENERATOR_TYPE_ENUM,
    GENERATOR_TYPE_DEPENDENCY_FIELD,
  ]
  const enumStore = useEnum()

  const columns = computed(() =>
    [
      {
        title: '字段',
        key: 'name',
        dataIndex: 'name',
        width: 200,
        align: 'left',
        ellipsis: true,
        tooltip: true,
        group: 'base',
      },
      {
        title: '说明',
        key: 'label',
        dataIndex: 'label',
        width: 160,
        align: 'left',
        ellipsis: true,
        tooltip: true,
        group: 'base',
      },
      {
        title: '默认生成方式',
        key: 'default_generator_type',
        dataIndex: 'default_generator_type',
        width: 150,
        group: 'config',
      },
      {
        title: '模板生成方式',
        key: 'override_generator_type',
        dataIndex: 'override_generator_type',
        width: 170,
        group: 'config',
      },
      {
        title: '生成配置',
        key: 'override_config',
        dataIndex: 'override_config',
        width: 260,
        group: 'config',
      },
      {
        title: '输出',
        key: 'output_enabled',
        dataIndex: 'output_enabled',
        width: 80,
        group: 'output',
      },
      {
        title: '输出名称',
        key: 'output_key',
        dataIndex: 'output_key',
        width: 180,
        group: 'output',
      },
      {
        title: '生成值（模拟）',
        key: 'preview_value',
        dataIndex: 'preview_value',
        width: 180,
        align: 'left',
        ellipsis: true,
        tooltip: true,
        group: 'preview',
      },
      {
        title: '状态',
        key: 'preview_valid',
        dataIndex: 'preview_valid',
        width: 110,
        group: 'preview',
      },
      {
        title: '结果说明',
        key: 'preview_message',
        dataIndex: 'preview_message',
        width: 180,
        align: 'left',
        ellipsis: true,
        tooltip: true,
        group: 'preview',
      },
    ].filter((item) => {
      if (item.group === 'config' && !props.showConfig) {
        return false
      }
      if (item.group === 'output' && !props.showOutput) {
        return false
      }
      if (item.group === 'preview' && !props.showPreview) {
        return false
      }
      return true
    })
  )

  const rows = computed(() => props.fields || [])
  const generatorOptions = computed(() =>
    (props.generatorOptions || [])
      .filter((item) => !REMOVED_GENERATOR_TYPES.includes(Number(item.value)))
      .map((item) => ({
        ...item,
        label: getGeneratorTypeTitle(item),
      }))
      .sort((left, right) => getGeneratorTypeOrder(left.value) - getGeneratorTypeOrder(right.value))
  )
  const overrideTypeOptions = computed(() => [
    { value: null, label: '不覆盖' },
    ...generatorOptions.value,
  ])

  function getOverrideTypeOptions(row: DataFactoryFieldRule) {
    if (normalizeGeneratorType(row.generator_type) === GENERATOR_TYPE_DEPENDENCY_FIELD) {
      return overrideTypeOptions.value
    }
    return overrideTypeOptions.value.filter(
      (item) => Number(item.value) !== GENERATOR_TYPE_DEPENDENCY_FIELD
    )
  }

  function enumTitle(value: unknown) {
    const title = generatorOptions.value.find(
      (it) => Number(it.value) === normalizeGeneratorType(value)
    )?.label
    return title || (value ?? '-')
  }

  function getGeneratorTypeOrder(value: unknown) {
    const index = GENERATOR_TYPE_ORDER.indexOf(Number(value))
    return index === -1 ? GENERATOR_TYPE_ORDER.length + Number(value) : index
  }

  function getGeneratorTypeTitle(option: EnumOption) {
    const titleMap: Record<number, string> = {
      [GENERATOR_TYPE_RANDOM_STRING]: '随机字符串（长度8）',
      [GENERATOR_TYPE_RANDOM_INTEGER]: '随机整数（1-100）',
      [GENERATOR_TYPE_RANDOM_DECIMAL]: '随机小数（1-100，2位）',
    }
    return titleMap[Number(option.value)] || option.label
  }

  function getOverrideRule(row: DataFactoryFieldRule): DataFactoryFieldOverrideRule | undefined {
    return props.fieldOverrides?.[row.name]
  }

  function getOverrideType(row: DataFactoryFieldRule) {
    const generatorType = getOverrideRule(row)?.generator_type
    return generatorType === undefined || generatorType === null
      ? null
      : normalizeGeneratorType(generatorType)
  }

  function updateOverride(row: DataFactoryFieldRule, rule?: DataFactoryFieldOverrideRule) {
    const next: DataFactoryFieldOverrides = { ...(props.fieldOverrides || {}) }
    if (!rule) {
      delete next[row.name]
    } else {
      next[row.name] = rule
    }
    emit('update:fieldOverrides', next)
  }

  function changeOverrideType(row: DataFactoryFieldRule, value: unknown) {
    if (value === null || value === undefined || value === '') {
      updateOverride(row)
      return
    }
    updateOverride(row, {
      generator_type: Number(value),
      generator_config: buildDefaultConfig(Number(value), row),
    })
  }

  function buildDefaultConfig(generatorType: number, row: DataFactoryFieldRule) {
    const normalizedType = normalizeGeneratorType(generatorType)
    if (normalizedType === GENERATOR_TYPE_SKIP) {
      return { reason: '模板跳过' }
    }
    if (normalizedType === GENERATOR_TYPE_DEPENDENCY_FIELD) {
      return {
        ...(row.generator_config || {}),
        template_id: null,
        field: row.generator_config?.field || 'id',
        strategy: row.generator_config?.strategy || 'reuse_or_create',
      }
    }
    if (normalizedType === GENERATOR_TYPE_FIXED) {
      return { value: '' }
    }
    if (normalizedType === GENERATOR_TYPE_ENUM) {
      return buildEnumGeneratorConfig(row)
    }
    if (normalizedType === GENERATOR_TYPE_RANDOM_STRING) {
      return pickGeneratorConfig(row.generator_config || {}, ['prefix', 'length'])
    }
    if (normalizedType === GENERATOR_TYPE_RANDOM_INTEGER) {
      return pickGeneratorConfig(row.generator_config || {}, ['min', 'max'])
    }
    if (normalizedType === GENERATOR_TYPE_RANDOM_DECIMAL) {
      return pickGeneratorConfig(row.generator_config || {}, ['min', 'max', 'precision'])
    }
    if (normalizedType === GENERATOR_TYPE_RELATIVE_TIME) {
      return pickGeneratorConfig(row.generator_config || {}, ['days', 'hours', 'minutes'])
    }
    if (normalizedType === GENERATOR_TYPE_UUID) {
      return pickGeneratorConfig(row.generator_config || {}, ['dash'])
    }
    if (normalizedType === GENERATOR_TYPE_FUNCTION) {
      return { value: '' }
    }
    return {}
  }

  function pickGeneratorConfig(config: Record<string, unknown>, keys: string[]) {
    return keys.reduce((result: Record<string, unknown>, key) => {
      if (config[key] !== undefined && config[key] !== null && config[key] !== '') {
        result[key] = config[key]
      }
      return result
    }, {})
  }

  function normalizeGeneratorType(value: unknown) {
    if (value === null || value === undefined || value === '') {
      return null
    }
    const numberValue = Number(value)
    return Number.isNaN(numberValue) ? value : numberValue
  }

  function getEnumOptionRows(row: DataFactoryFieldRule) {
    const overrideConfig = getOverrideRule(row)?.generator_config || {}
    const sourceConfig = Object.keys(overrideConfig).length
      ? overrideConfig
      : row.generator_config || {}
    const optionRows = Array.isArray(sourceConfig.options) ? sourceConfig.options : []
    if (optionRows.length) {
      return optionRows.map((option: EnumOption) => ({
        label: option.label ?? String(option.value ?? ''),
        value: option.value,
      }))
    }
    const values = sourceConfig.values || row.enum_values || []
    return values.map((value: unknown) => ({
      label: String(value),
      value,
    }))
  }

  function getEnumSelectOptions(row: DataFactoryFieldRule) {
    return getEnumOptionRows(row).map((option: EnumOption) => ({
      label: `${option.label}（${formatValue(option.value)}）`,
      value: option.value,
    }))
  }

  function buildEnumGeneratorConfig(row: DataFactoryFieldRule, value?: unknown) {
    const options = getEnumOptionRows(row)
    const values = options.map((option: EnumOption) => option.value)
    const defaultValue =
      value ??
      getOverrideRule(row)?.generator_config?.value ??
      row.generator_config?.value ??
      values[0]
    return {
      ...(row.generator_config || {}),
      values,
      options,
      value: defaultValue,
    }
  }

  function isEnumConfig(row: DataFactoryFieldRule) {
    const overrideType = getOverrideType(row)
    return overrideType === GENERATOR_TYPE_ENUM
  }

  function isDependencyConfig(row: DataFactoryFieldRule) {
    const overrideType = getOverrideType(row)
    return (
      overrideType === GENERATOR_TYPE_DEPENDENCY_FIELD ||
      (overrideType === null &&
        normalizeGeneratorType(row.generator_type) === GENERATOR_TYPE_DEPENDENCY_FIELD)
    )
  }

  function getEffectiveEnumValue(row: DataFactoryFieldRule) {
    const override = getOverrideRule(row)
    if (override) {
      return override.generator_config?.value
    }
    return row.generator_config?.value
  }

  function changeEnumOverrideValue(row: DataFactoryFieldRule, value: unknown) {
    if (value === null || value === undefined || value === '') {
      updateOverride(row)
      return
    }
    updateOverride(row, {
      generator_type: GENERATOR_TYPE_ENUM,
      generator_config: buildEnumGeneratorConfig(row, value),
    })
  }

  function getDependencyBaseConfig(row: DataFactoryFieldRule) {
    return row.generator_config || {}
  }

  function getDependencyEffectiveConfig(row: DataFactoryFieldRule) {
    return {
      ...getDependencyBaseConfig(row),
      ...(getOverrideRule(row)?.generator_config || {}),
    }
  }

  function getDependencyEntityId(row: DataFactoryFieldRule) {
    return getDependencyBaseConfig(row).dependency_entity_id
  }

  function getDependencyEntityDisplay(row: DataFactoryFieldRule) {
    const config = getDependencyBaseConfig(row)
    const dependencyEntityId = config.dependency_entity_id
    const targetField = config.field || 'id'
    if (!dependencyEntityId) {
      return ''
    }
    return `依赖实体 ID ${dependencyEntityId}，取 ${targetField} 字段`
  }

  function getDependencyTemplateId(row: DataFactoryFieldRule) {
    if (getOverrideType(row) === null) {
      return null
    }
    return getDependencyEffectiveConfig(row).template_id || null
  }

  function isDependencyTemplateSelectDisabled(row: DataFactoryFieldRule) {
    return getOverrideType(row) === null
  }

  function getDependencyTemplatePlaceholder(row: DataFactoryFieldRule) {
    if (!getDependencyEntityId(row)) {
      return '请先在数据实体字段规则中选择依赖实体'
    }
    if (isDependencyTemplateSelectDisabled(row)) {
      return '使用数据实体默认模板'
    }
    return '请选择依赖状态模板'
  }

  function getDependencyTemplateOptions(row: DataFactoryFieldRule) {
    const dependencyEntityId = getDependencyEntityId(row)
    if (!dependencyEntityId) {
      return []
    }
    return props.dependencyTemplateOptions?.[String(dependencyEntityId)] || []
  }

  function changeDependencyTemplateValue(row: DataFactoryFieldRule, value: unknown) {
    const dependencyEntityId = getDependencyEntityId(row)
    if (!dependencyEntityId || value === null || value === undefined || value === '') {
      updateOverride(row)
      return
    }
    updateOverride(row, {
      generator_type: GENERATOR_TYPE_DEPENDENCY_FIELD,
      generator_config: {
        ...getDependencyBaseConfig(row),
        ...(getOverrideRule(row)?.generator_config || {}),
        dependency_entity_id: Number(dependencyEntityId),
        template_id: Number(value),
        field: getDependencyBaseConfig(row).field || 'id',
        strategy: getDependencyEffectiveConfig(row).strategy || 'reuse_or_create',
      },
    })
  }

  function formatValue(value: unknown) {
    if (value === null || value === undefined) {
      return 'null'
    }
    if (typeof value === 'object') {
      return JSON.stringify(value)
    }
    return String(value)
  }

  function formatPreviewValue(value: unknown) {
    if (value === null || value === undefined || value === '') {
      return '空'
    }
    return formatValue(value)
  }

  function getPreviewItem(row: DataFactoryFieldRule) {
    return (props.previewFields || []).find((item: FactoryPreviewField) => item.name === row.name) || row
  }

  function isDisabledConfig(row: DataFactoryFieldRule) {
    const generatorType = getOverrideType(row)
    return [
      null,
      GENERATOR_TYPE_SKIP,
      GENERATOR_TYPE_RANDOM_STRING,
      GENERATOR_TYPE_RANDOM_INTEGER,
      GENERATOR_TYPE_RANDOM_DECIMAL,
      GENERATOR_TYPE_NOW,
      GENERATOR_TYPE_RELATIVE_TIME,
      GENERATOR_TYPE_UUID,
      GENERATOR_TYPE_DEPENDENCY_FIELD,
    ].includes(generatorType)
  }

  function getConfigInputValue(row: DataFactoryFieldRule) {
    if (getOverrideType(row) === null) {
      return getDefaultConfigDisplayValue(row)
    }
    if (isDisabledConfig(row)) {
      return ''
    }
    const config = getOverrideRule(row)?.generator_config || {}
    if (config.value !== undefined && config.value !== null) {
      return String(config.value)
    }
    return ''
  }

  function getDefaultConfigDisplayValue(row: DataFactoryFieldRule) {
    const generatorType = normalizeGeneratorType(row.generator_type)
    const config = row.generator_config || {}
    if (generatorType === GENERATOR_TYPE_ENUM) {
      if (config.value !== undefined && config.value !== null) {
        const option = getEnumOptionRows(row).find((item: EnumOption) => item.value === config.value)
        return option
          ? `${option.label}（${formatValue(option.value)}）`
          : formatValue(config.value)
      }
      return ''
    }
    if (config.value !== undefined && config.value !== null) {
      return String(config.value)
    }
    if (generatorType === GENERATOR_TYPE_SKIP) {
      return config.reason || '数据库生成'
    }
    if (generatorType === GENERATOR_TYPE_DEPENDENCY_FIELD) {
      const targetField = config.field || 'id'
      if (config.alias) {
        return `${config.alias}.${targetField}`
      }
      if (config.template_id) {
        return `template:${config.template_id}.${targetField}`
      }
      if (config.dependency_entity_id) {
        return `entity:${config.dependency_entity_id}.${targetField}（默认模板）`
      }
      return `未配置依赖实体.${targetField}`
    }
    return ''
  }

  function getConfigPlaceholder(row: DataFactoryFieldRule) {
    const generatorType = getOverrideType(row)
    if (generatorType === null) {
      return getDefaultConfigDisplayValue(row) || enumTitle(row.generator_type)
    }
    if (isDisabledConfig(row)) {
      return '自动生成'
    }
    if (generatorType === GENERATOR_TYPE_FIXED) {
      return '输入值'
    }
    if (generatorType === GENERATOR_TYPE_ENUM) {
      return '选枚举'
    }
    if (generatorType === GENERATOR_TYPE_FUNCTION) {
      return '测试方法'
    }
    return '生成配置'
  }

  function changeOverrideConfigValue(row: DataFactoryFieldRule, value: string) {
    if (isDisabledConfig(row)) {
      return
    }
    const rule = getOverrideRule(row)
    if (!rule) {
      return
    }
    updateOverride(row, {
      ...rule,
      generator_config: { value },
    })
  }

  function getOutputItem(row: DataFactoryFieldRule) {
    return (props.outputConfig || []).find((item) => item.field === row.name)
  }

  function isOutputEnabled(row: DataFactoryFieldRule) {
    return Boolean(getOutputItem(row))
  }

  function getOutputKey(row: DataFactoryFieldRule) {
    return getOutputItem(row)?.key || row.name
  }

  function changeOutputEnabled(row: DataFactoryFieldRule, value: unknown) {
    const enabled = Boolean(value)
    const next = (props.outputConfig || []).filter((item) => item.field !== row.name)
    if (enabled) {
      next.push({ field: row.name, key: row.name })
    }
    emit('update:outputConfig', next)
  }

  function changeOutputKey(row: DataFactoryFieldRule, value: string) {
    const next = (props.outputConfig || []).map((item) => {
      if (item.field !== row.name) {
        return item
      }
      return {
        ...item,
        key: value || row.name,
      }
    })
    emit('update:outputConfig', next)
  }
</script>

<style scoped>
  .mango-field-config-table-region {
    min-height: 0;
    min-width: 0;
    overflow: hidden;
  }
</style>
