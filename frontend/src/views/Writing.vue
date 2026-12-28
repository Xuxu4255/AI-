<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { ElAlert, ElButton, ElCard, ElInput } from 'element-plus'
import { Download, EditPen } from '@element-plus/icons-vue'
import { user } from '../session'

const draftKey = 'knowledge-library-writing-' + user.value.uid
const draft = reactive({ title: '', content: '' })
const storageError = ref(false)
const count = computed(() => Array.from(draft.content.replace(/\s/g, '')).length)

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

function exportText() {
  const title = draft.title.trim()
  const text = title ? title + '\n\n' + draft.content : draft.content
  const file = new Blob([text], { type: 'text/plain;charset=utf-8' })
  const link = document.createElement('a')
  link.href = URL.createObjectURL(file)
  link.download = (title || '未命名文稿').replace(/[\\/:*?"<>|]/g, '_').slice(0, 80) + '.txt'
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 1000)
}
</script>

<template>
  <section class="page">
    <div class="page-heading row">
      <h1><EditPen class="heading-icon" />写作</h1>
      <ElButton type="primary" :icon="Download" :disabled="!count && !draft.title.trim()" @click="exportText">
        导出 TXT
      </ElButton>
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
