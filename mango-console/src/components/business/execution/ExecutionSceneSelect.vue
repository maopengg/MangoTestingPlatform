<template>
  <a-tooltip :content="conflictText || rules?.description || '正在加载执行场景规则'">
    <a-select
      v-bind="$attrs"
      :model-value="modelValue"
      :options="sceneOptions"
      :disabled="Boolean($attrs.disabled) || !rules"
      :error="Boolean(conflictText)"
      @update:model-value="emit('update:modelValue', $event)"
    />
  </a-tooltip>
</template>

<script lang="ts">
  export default { inheritAttrs: false }
</script>
<script setup lang="ts">
  import { computed } from 'vue'
  import { useEnum } from '@/store/modules/get-enum'
  import { executionSceneConflict } from '@/components/business/execution/execution-scene-policy'

  interface SceneOption { value: string | number; label: string; disabled?: boolean }
  const props = withDefaults(defineProps<{
    modelValue?: string[] | null
    options?: SceneOption[]
  }>(), { modelValue: () => [], options: () => [] })
  const emit = defineEmits<{ (event: 'update:modelValue', value: string[]): void }>()
  const enumStore = useEnum()
  const rules = computed(() => enumStore.execution_scene_constraints)
  const selected = computed(() => props.modelValue || [])
  const title = (key: string) => enumStore.api_case_scenario_tag.find(item => item.value === key)?.label || key
  const conflictText = computed(() => {
    const conflict = executionSceneConflict(selected.value, rules.value)
    if (conflict.length) return `执行场景冲突：${conflict.map(title).join('、')}，请移除冲突标签`
    return ''
  })
  const sceneOptions = computed(() => props.options.map(option => {
    const key = String(option.value)
    // 已选冲突项仍可移除，不自动删除用户维护的历史标签。
    if (selected.value.includes(key)) return { ...option, disabled: false }
    return { ...option, disabled: option.disabled ||
      executionSceneConflict([...selected.value, key], rules.value).length > 0 }
  }))
</script>
