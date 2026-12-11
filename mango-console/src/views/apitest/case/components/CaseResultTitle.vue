<template>
  <a-space :size="4">
    <span>结果</span>
    <a-tooltip :trigger="['hover', 'focus']">
      <IconQuestionCircle tabindex="0" aria-label="用例结果说明" />
      <template #content>
        <div class="mango-case-result-help">表格显示该行发布状态最近一次完成的结果。悬停可按发布状态和环境逐行查看。</div>
      </template>
    </a-tooltip>
  </a-space>
</template>

<script setup lang="ts">
  import { IconQuestionCircle } from '@arco-design/web-vue/es/icon'
</script>

<style scoped>
  .mango-case-result-help {
    max-width: 360px;
  }
</style>
