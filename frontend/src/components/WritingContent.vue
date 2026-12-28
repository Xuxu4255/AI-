<script setup>
import { computed } from 'vue'
import { ElButton, ElMessage } from 'element-plus'
import { CopyDocument } from '@element-plus/icons-vue'
import 'highlight.js/styles/github.css'
import { highlightCode, parseBlocks, structureHtml } from '../writingBlocks'
import '../writingStructures.css'

const props = defineProps({ content: { type: String, default: '' } })
const blocks = computed(() => parseBlocks(props.content))

async function copyCode(text) {
  try {
    await navigator.clipboard.writeText(text)
    ElMessage.success('代码已复制')
  } catch {
    ElMessage.warning('无法访问剪贴板，请选中代码手动复制。')
  }
}
</script>

<template>
  <div class="note-content">
    <template v-for="(block, index) in blocks" :key="index">
      <div v-if="block.type === 'text'" class="prose">{{ block.text }}</div>
      <div v-else-if="block.type === 'table' || block.type === 'mindmap'"
        class="writing-structure" tabindex="0" v-html="structureHtml(block)"></div>
      <div v-else class="code-block">
        <div class="code-header">
          <span>{{ block.language || '纯文本' }}</span>
          <ElButton link size="small" :icon="CopyDocument" @click="copyCode(block.text)">复制代码</ElButton>
        </div>
        <pre tabindex="0"><code v-html="highlightCode(block)"></code></pre>
      </div>
    </template>
  </div>
</template>

<style scoped>
.note-content { min-width: 0; line-height: 1.9; }
.prose { white-space: pre-wrap; overflow-wrap: anywhere; }
.code-block { margin: 12px 0; border: 1px solid var(--el-border-color); border-radius: 6px; overflow: hidden; }
.code-block:first-child { margin-top: 0; }
.code-block:last-child { margin-bottom: 0; }
.code-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 6px 12px;
  background: var(--el-fill-color);
  color: var(--el-text-color-regular);
  font-size: 13px;
}
pre { margin: 0; overflow-x: auto; padding: 14px; background: #f8fafc; tab-size: 4; }
code { font: 14px/1.65 Consolas, "Courier New", monospace; }
</style>
