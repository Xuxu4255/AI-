<script setup>
import { computed, ref } from 'vue'
import { ElButton, ElDialog, ElInput, ElInputNumber } from 'element-plus'
import { Grid, Share } from '@element-plus/icons-vue'
import { insertFence } from '../../writingBlocks'
import { readMindmap, tableSource } from '../../writingStructures'
import WritingContent from '../WritingContent.vue'

defineProps({ disabled: Boolean })
const emit = defineEmits(['insert'])
const open = defineModel({ type: Boolean })
const isTable = ref(true)
const rows = ref(2)
const columns = ref(3)
const cells = ref([])
const outline = ref('')
const root = computed(() => readMindmap(outline.value))
const mapSource = computed(() => {
  const text = outline.value.trimEnd()
  return insertFence(text, 0, text.length, 'mindmap').content.trimEnd()
})

function show(table) {
  isTable.value = table
  if (table) {
    rows.value = 2
    columns.value = 3
    cells.value = Array.from({ length: 51 }, () => Array(12).fill(''))
  } else {
    outline.value = '中心主题\n  分支一\n    要点一\n    要点二\n  分支二\n    要点三\n    要点四'
  }
  open.value = true
}

function insert() {
  if (isTable.value) {
    const values = cells.value.slice(0, rows.value + 1).map((row) => row.slice(0, columns.value))
    values[0] = values[0].map((value, i) => value.trim() || '列' + (i + 1))
    emit('insert', tableSource(values))
  } else {
    emit('insert', mapSource.value)
  }
  open.value = false
}
</script>

<template>
  <ElButton :icon="Grid" :disabled="disabled" @click="show(true)">插入表格</ElButton>
  <ElButton :icon="Share" :disabled="disabled" @click="show(false)">思维导图</ElButton>
  <ElDialog
    v-model="open"
    :title="isTable ? '插入表格' : '插入括号式思维导图'"
    :width="isTable ? 'min(720px, 94vw)' : 'min(900px, 94vw)'"
    top="7vh"
    :close-on-click-modal="false"
    destroy-on-close
  >
    <div v-if="isTable" class="table-builder">
      <div class="toolbar">
        <label
          >数据行
          <ElInputNumber
            v-model="rows"
            :min="1"
            :max="50"
            :precision="0"
            :value-on-clear="2"
            aria-label="数据行数"
        /></label>
        <label
          >列
          <ElInputNumber
            v-model="columns"
            :min="1"
            :max="12"
            :precision="0"
            :value-on-clear="3"
            aria-label="列数"
        /></label>
      </div>
      <p class="muted">首行为表头。可以直接填写，也可以插入后在正文里编辑。</p>
      <div class="table-scroll">
        <table>
          <tbody>
            <tr v-for="row in (rows || 0) + 1" :key="row">
              <td v-for="col in columns" :key="col">
                <input
                  v-model="cells[row - 1][col - 1]"
                  :placeholder="row === 1 ? '列' + col : ''"
                  :aria-label="(row === 1 ? '表头' : '第' + (row - 1) + '行') + '第' + col + '列'"
                />
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
    <div v-else class="map-builder">
      <div>
        <p>第一行写中心主题，每行一个节点。行首加两个空格，表示下一级分支。</p>
        <ElInput
          v-model="outline"
          type="textarea"
          :rows="10"
          resize="vertical"
          aria-label="导图大纲"
        />
      </div>
      <div class="map-preview">
        <WritingContent v-if="root" :content="mapSource" />
        <p v-else role="alert">请在第一行顶格写一个主题，其他节点都要缩进，最多支持 32 层。</p>
      </div>
    </div>
    <template #footer>
      <ElButton @click="open = false">取消</ElButton>
      <ElButton
        type="primary"
        :disabled="disabled || (isTable ? !rows || !columns : !root)"
        @click="insert"
      >
        插入正文
      </ElButton>
    </template>
  </ElDialog>
</template>

<style scoped>
.table-builder,
.map-builder {
  display: grid;
  gap: 12px;
  grid-template-columns: minmax(0, 1fr);
  max-height: 62dvh;
  overflow: auto;
}
.table-scroll,
.map-preview {
  overflow: auto;
}
table {
  width: 100%;
  border-collapse: collapse;
}
td {
  border: 1px solid var(--el-border-color);
  padding: 0;
}
input {
  display: block;
  width: 100%;
  min-width: 104px;
  border: none;
  background: var(--writing-canvas, white);
  color: var(--el-text-color-primary);
  padding: 10px 12px;
  font: inherit;
}
input:focus {
  outline: 2px solid var(--el-color-primary);
  outline-offset: -2px;
}
tr:first-child input {
  background: var(--writing-line, #edf4fc);
  font-weight: 600;
}
.map-builder p {
  line-height: 1.7;
  margin-bottom: 10px;
}
.map-builder :deep(textarea) {
  font-family: Consolas, 'Microsoft YaHei', monospace;
  line-height: 1.7;
}
.map-preview :deep(.writing-structure) {
  margin: 0;
}
.map-preview [role='alert'] {
  color: var(--el-color-danger);
}
@media (min-width: 800px) {
  .map-builder {
    grid-template-columns: 32% minmax(0, 1fr);
    gap: 20px;
  }
}
</style>
