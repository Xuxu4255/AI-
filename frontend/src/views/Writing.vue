<script setup>
import { computed, reactive, ref, watch } from 'vue'
import {
  ElAlert, ElButton, ElCard, ElDropdown, ElDropdownItem, ElDropdownMenu, ElIcon, ElInput, ElMessage,
} from 'element-plus'
import { ArrowDown, Download, EditPen } from '@element-plus/icons-vue'
import { user } from '../session'
import { createExport } from '../writingExport'

const draftKey = 'knowledge-library-writing-' + user.value.uid
const draft = reactive({ title: '', content: '' })
const storageError = ref(false)
const exporting = ref(false)
const count = computed(() => Array.from(draft.content.replace(/\s/g, '')).length)
const exportDisabled = computed(() => exporting.value || (!count.value && !draft.title.trim()))

try {
  const saved = JSON.parse(localStorage.getItem(draftKey))
  if (typeof saved?.title === 'string' && typeof saved?.content === 'string') {
    draft.title = saved.title
    draft.content = saved.content
  }
} catch {
  storageError.value = true
}

watch(draft, () => {
  try {
    if (draft.title || draft.content) localStorage.setItem(draftKey, JSON.stringify(draft))
    else localStorage.removeItem(draftKey)
    storageError.value = false
  } catch {
    storageError.value = true
  }
})

async function exportDraft(format) {
  if (exportDisabled.value) return
  exporting.value = true
  try {
    const { filename, blob } = await createExport(draft, format)
    const link = document.createElement('a')
    link.href = URL.createObjectURL(blob)
    link.download = filename
    link.click()
    setTimeout(() => URL.revokeObjectURL(link.href), 1000)
  } catch {
    ElMessage.error('文稿导出失败，请重试或选择其他格式。')
  } finally {
    exporting.value = false
  }
}
</script>

<template>
  <section class="page">
    <div class="page-heading row">
      <h1><EditPen class="heading-icon" />写作</h1>
      <ElDropdown trigger="click" :disabled="exportDisabled" @command="exportDraft">
        <ElButton type="primary" :icon="Download" :loading="exporting" :disabled="exportDisabled">
          导出<ElIcon class="el-icon--right"><ArrowDown /></ElIcon>
        </ElButton>
        <template #dropdown>
          <ElDropdownMenu>
            <ElDropdownItem command="html">网页（HTML）</ElDropdownItem>
            <ElDropdownItem command="txt">纯文本（TXT）</ElDropdownItem>
            <ElDropdownItem command="md">Markdown（MD）</ElDropdownItem>
            <ElDropdownItem command="docx">Word（DOCX）</ElDropdownItem>
          </ElDropdownMenu>
        </template>
      </ElDropdown>
    </div>
    <ElAlert v-if="storageError" title="无法读写本地草稿，请在离开前导出文稿。" type="warning" show-icon :closable="false" />
    <ElCard shadow="never" class="writing-card">
      <ElInput v-model="draft.title" size="large" aria-label="标题" placeholder="输入文章标题" />
      <ElInput v-model="draft.content" type="textarea" aria-label="正文" placeholder="开始写作…"
        :rows="16" resize="vertical" />
      <div class="row muted">
        <span>{{ count }} 字</span>
        <span v-if="!storageError">草稿自动保存在此浏览器</span>
      </div>
    </ElCard>
  </section>
</template>

<style scoped>
.writing-card :deep(.el-card__body) { display: grid; gap: 16px; }
.writing-card :deep(.el-input__inner) { font-size: 18px; font-weight: 600; }
.writing-card :deep(.el-textarea__inner) {
  min-height: 50dvh;
  padding: 14px 16px;
  font: 16px/1.9 "Microsoft YaHei", system-ui, sans-serif;
}
</style>
