<template>
  <div class="mango-datasource-editor">
    <div class="mango-datasource-editor__toolbar">
      <span>{{ title }}</span>
      <div class="mango-datasource-editor__tools">
        <a-button v-if="kind === 'es' || kind === 'redis'" size="small" :disabled="disabled" @click="openExpanded">展开编辑</a-button>
        <a-radio-group v-if="kind !== 'unknown'" :model-value="rawMode" type="button" size="small" :disabled="disabled" @change="switchMode">
          <a-radio :value="false">结构化</a-radio><a-radio :value="true">原始配置</a-radio>
        </a-radio-group>
      </div>
    </div>
    <a-textarea v-if="rawMode || kind === 'unknown'" v-model="draft.raw" :disabled="disabled" :auto-size="{ minRows: 3, maxRows: 16 }"
      aria-label="原始数据源操作" placeholder="填写原始配置；未选择数据源时不会猜测类型" @input="changed" @blur="commit" />
    <template v-else-if="kind === 'es'">
      <div class="mango-datasource-editor__request">
        <label>Method<a-select v-model="draft.method" :disabled="disabled" :options="methods" allow-create allow-search @change="changed(); commit()" /></label>
        <label>Path<a-input v-model="draft.path" :disabled="disabled" placeholder="/${{es_index}}/_doc/${{document_id}}" @input="changed" @blur="commit" /></label>
      </div>
      <label>Params JSON<a-textarea v-model="draft.params" :disabled="disabled" :auto-size="{ minRows: 2, maxRows: 10 }" aria-label="ES Params JSON" @input="changed" @blur="commit" /></label>
      <div class="mango-datasource-editor__toolbar"><span>Body（留空不发送请求体）</span>
        <a-select v-model="draft.bodyFormat" :disabled="disabled" :options="['json', 'ndjson']" aria-label="ES Body格式" @change="changed(); commit()" />
      </div>
      <a-textarea v-model="draft.body" :disabled="disabled" :auto-size="{ minRows: 3, maxRows: 16 }" aria-label="ES Body" placeholder="任意业务JSON；NDJSON模式逐行填写JSON" @input="changed" @blur="commit" />
    </template>
    <template v-else-if="kind === 'redis'">
      <label>Command<a-input v-model="draft.command" :disabled="disabled" placeholder="例如 HGET、HSET、DEL；子命令放入Args" @input="changed" @blur="commit" /></label>
      <label>Args JSON<a-textarea v-model="draft.args" :disabled="disabled" :auto-size="{ minRows: 3, maxRows: 16 }" aria-label="Redis Args JSON" placeholder='["${{key}}", "${{field}}"]' @input="changed" @blur="commit" /></label>
    </template>
    <template v-else>
      <label>SQL<a-textarea v-model="draft.sql" :disabled="disabled" :auto-size="{ minRows: 3, maxRows: 16 }" aria-label="SQL语句" placeholder="填写SQL，支持 :name 参数和执行变量" @input="changed" @blur="commit" /></label>
      <label>Parameters JSON（可选）<a-textarea v-model="draft.parameters" :disabled="disabled" :auto-size="{ minRows: 2, maxRows: 8 }" aria-label="SQL参数JSON" @input="changed" @blur="commit" /></label>
    </template>
    <span v-if="error" class="mango-datasource-editor__error" role="alert" data-feedback-kind="validation">{{ error }}</span>
    <MangoJsonEditDrawer :visible="expanded" :model-value="draft[expandedField]" :title="expandedTitle"
      @update:visible="expanded = $event" @save="saveExpanded">
      <template #before-editor><span v-if="error" class="mango-datasource-editor__error" role="alert">{{ error }}</span></template>
    </MangoJsonEditDrawer>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { objectJson, operationDraft, operationKind, serializeOperation } from './datasource-operation'
import type { OperationEditorSnapshot } from './datasource-operation'
import { cloneLosslessJson } from '@/utils/serialization/lossless-json'
import MangoJsonEditDrawer from '@/components/editors/MangoJsonEditDrawer.vue'

const props = defineProps<{ modelValue: string; dbType?: number; disabled?: boolean; initialSnapshot?: OperationEditorSnapshot }>()
const emit = defineEmits<{
  (e: 'update:modelValue', value: string): void
  (e: 'draft-change', pending: boolean): void
  (e: 'blur'): void
  (e: 'draft-state', state: OperationEditorSnapshot): void
}>()
const kind = computed(() => operationKind(props.dbType))
const title = computed(() => ({ sql: 'SQL操作', es: 'Elasticsearch请求', redis: 'Redis命令', unknown: '数据源操作（类型待加载）' })[kind.value])
const methods = ['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'HEAD', 'OPTIONS']
const rawMode = ref(false), error = ref('')
const draft = ref(operationDraft('', kind.value))
const expanded = ref(false)
const expandedField = ref<'raw' | 'body' | 'args'>('body')
const expandedTitle = computed(() => ({ raw: '原始配置', body: 'ES Body', args: 'Redis Args' })[expandedField.value])
function openExpanded() {
  expandedField.value = rawMode.value ? 'raw' : kind.value === 'redis' ? 'args' : 'body'
  expanded.value = true
}
function saveExpanded(value: string) {
  if (props.disabled) return
  draft.value[expandedField.value] = value
  changed()
  if (commit()) expanded.value = false
}
let emitted: string | undefined
let initialized = false
watch(() => [props.modelValue, kind.value] as const, ([value]) => {
  if (!initialized && props.initialSnapshot) {
    initialized = true; draft.value = cloneLosslessJson(props.initialSnapshot.draft); rawMode.value = props.initialSnapshot.rawMode
    emit('draft-change', props.initialSnapshot.pending)
    return
  }
  initialized = true
  if (value === emitted) { emitted = undefined; return }
  try {
    draft.value = operationDraft(value, kind.value); error.value = ''
    if (kind.value === 'es' && value.trim()) {
      const saved = objectJson(value)
      if (!('method' in saved) && typeof saved.index === 'string' && 'query' in saved) rawMode.value = true
    }
  }
  catch (cause) { draft.value = operationDraft('', kind.value); draft.value.raw = value; rawMode.value = true; error.value = cause instanceof Error ? cause.message : '请检查原始配置' }
}, { immediate: true })
function snapshot(pending: boolean) { emit('draft-state', { draft: cloneLosslessJson(draft.value), rawMode: rawMode.value, pending }) }
function changed() { snapshot(true); emit('draft-change', true) }
function commit(notifyBlur: unknown = true) {
  try {
    const value = serializeOperation(draft.value, kind.value, rawMode.value)
    error.value = ''; emitted = value
    emit('update:modelValue', value); snapshot(false); emit('draft-change', false)
    if (notifyBlur !== false) emit('blur')
    return true
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : '配置格式不正确'
    emit('draft-change', true)
    return false
  }
}
function switchMode(value: unknown) {
  if (value === true) {
    try { draft.value.raw = serializeOperation(draft.value, kind.value, false); rawMode.value = true }
    catch (cause) { error.value = cause instanceof Error ? cause.message : '请先修正配置' }
  } else {
    try { draft.value = operationDraft(draft.value.raw, kind.value); rawMode.value = false; error.value = '' }
    catch (cause) { error.value = cause instanceof Error ? cause.message : '无法转换，原文已保留' }
  }
}
defineExpose({ validate: () => commit(false) })
</script>

<style scoped>
.mango-datasource-editor { display: grid; gap: 8px; min-width: 0; }
.mango-datasource-editor label { display: grid; gap: 4px; color: var(--m-text-2); font-size: 12px; min-width: 0; }
.mango-datasource-editor__toolbar { display: flex; align-items: center; justify-content: space-between; gap: 8px; color: var(--m-text-2); font-size: 12px; }
.mango-datasource-editor__tools { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.mango-datasource-editor__toolbar :deep(.arco-select) { width: 110px; }
.mango-datasource-editor__request { display: grid; grid-template-columns: 130px minmax(0, 1fr); gap: 8px; }
.mango-datasource-editor :deep(textarea) { font-family: var(--m-font-mono, monospace); line-height: 1.6; }
.mango-datasource-editor__error { color: var(--m-danger); font-size: 12px; }
@media (max-width: 600px) { .mango-datasource-editor__request { grid-template-columns: minmax(0, 1fr); } .mango-datasource-editor__toolbar { flex-wrap: wrap; } }
</style>
