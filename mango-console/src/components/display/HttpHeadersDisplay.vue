<template>
  <div class="mango-http-headers">
    <div class="mango-http-headers__toolbar">
      <button
        type="button"
        class="mango-http-headers__toggle"
        :aria-expanded="expanded"
        @click="expanded = !expanded"
      >
        <IconRight class="mango-http-headers__chevron" aria-hidden="true" />
        <strong>{{ title || 'HTTP 头信息' }}</strong>
      </button>
      <a-button type="outline" size="small" :loading="copying" :disabled="!hasHeaders"
        :aria-label="title ? `复制${title} JSON` : '复制 JSON'" @click="copyJson">
        复制 JSON
      </a-button>
    </div>
    <template v-if="expanded">
      <div v-if="headers.rows.length" class="mango-http-headers__scroll" role="region"
        :aria-label="title || 'HTTP 头信息'" tabindex="0">
        <table class="mango-http-headers__table">
          <thead>
            <tr><th scope="col">键</th><th scope="col">值</th></tr>
          </thead>
          <tbody>
            <tr v-for="(row, index) in headers.rows" :key="index">
              <th scope="row">{{ row.name }}</th>
              <td>{{ formatHttpHeaderValue(row.value) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <pre v-else-if="headers.raw" class="mango-http-headers__raw">{{ headers.raw }}</pre>
      <div v-else class="mango-http-headers__empty">暂无头信息</div>
    </template>
  </div>
</template>

<script setup lang="ts">
  import { computed, ref } from 'vue'
  import { Message } from '@arco-design/web-vue'
  import { IconRight } from '@arco-design/web-vue/es/icon'
  import { writeClipboardText } from '@/utils/clipboard'
  import { stringifyLosslessJson } from '@/utils/serialization/lossless-json'
  import { formatHttpHeaderValue, readHttpHeaders } from './http-headers'

  const props = defineProps<{ data?: unknown; title?: string }>()
  const headers = computed(() => readHttpHeaders(props.data))
  const hasHeaders = computed(() => headers.value.rows.length > 0 || Boolean(headers.value.raw))
  const expanded = ref(false)
  const copying = ref(false)

  async function copyJson() {
    if (copying.value || !hasHeaders.value) return
    copying.value = true
    try {
      await writeClipboardText(stringifyLosslessJson(headers.value.payload, 2))
      Message.success('已复制 JSON')
    } catch {
      Message.error('复制失败，请重试')
    } finally {
      copying.value = false
    }
  }
</script>

<style scoped>
  .mango-http-headers {
    align-self: start;
    min-width: 0;
    overflow: hidden;
    border: 1px solid var(--m-border);
    border-radius: var(--m-radius-md);
    background: var(--m-surface);
    color: var(--m-text);
  }

  .mango-http-headers__toolbar {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 8px;
    padding: 6px 10px;
  }

  .mango-http-headers__toolbar .arco-btn {
    margin-inline-start: auto;
  }

  .mango-http-headers__toggle {
    display: flex;
    flex: 1;
    align-items: center;
    gap: 6px;
    min-width: 0;
    padding: 3px 0;
    border: 0;
    border-radius: var(--m-radius-sm);
    background: transparent;
    color: inherit;
    font: inherit;
    text-align: start;
    cursor: pointer;
  }

  .mango-http-headers__toggle:hover,
  .mango-http-headers__toggle:focus-visible {
    color: var(--m-primary);
  }

  .mango-http-headers__toggle:focus-visible {
    outline: 1px solid var(--m-primary);
    outline-offset: 2px;
  }

  .mango-http-headers__chevron {
    flex: none;
  }

  .mango-http-headers__toggle[aria-expanded='true'] .mango-http-headers__chevron {
    transform: rotate(90deg);
  }

  .mango-http-headers__scroll,
  .mango-http-headers__raw {
    max-height: min(264px, 42vh);
    overflow: auto;
  }

  .mango-http-headers__scroll {
    border-top: 1px solid var(--m-border);
  }

  .mango-http-headers__table {
    width: 100%;
    table-layout: fixed;
    border-collapse: separate;
    border-spacing: 0;
    font-size: 13px;
    text-align: start;
  }

  .mango-http-headers__table thead th:first-child {
    width: 32%;
  }

  .mango-http-headers__table th,
  .mango-http-headers__table td {
    padding: 5px 10px;
    text-align: start;
    vertical-align: top;
    overflow-wrap: anywhere;
  }

  .mango-http-headers__table thead th {
    position: sticky;
    inset-block-start: 0;
    border-bottom: 1px solid var(--m-border);
    background: var(--m-surface-soft);
  }

  .mango-http-headers__table tbody tr + tr > * {
    border-top: 1px solid var(--m-border);
  }

  .mango-http-headers__table td,
  .mango-http-headers__table th + th {
    border-inline-start: 1px solid var(--m-border);
  }

  .mango-http-headers__table td,
  .mango-http-headers__raw {
    white-space: pre-wrap;
  }

  .mango-http-headers__raw,
  .mango-http-headers__empty {
    margin: 0;
    padding: 8px 12px;
    border-top: 1px solid var(--m-border);
    overflow-wrap: anywhere;
  }

  .mango-http-headers__empty {
    color: var(--m-muted);
  }
</style>
