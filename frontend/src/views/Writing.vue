<script setup>
import { computed, nextTick, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import {
  ElAlert, ElButton, ElCard, ElDropdown, ElDropdownItem, ElDropdownMenu, ElIcon, ElInput, ElMessage,
  ElOption, ElRadioButton, ElRadioGroup, ElSelect,
} from 'element-plus'
import { ArrowDown, Download, EditPen, FolderAdd, Plus } from '@element-plus/icons-vue'
import { api } from '../api'
import NewKnowledgeCategory from '../components/NewKnowledgeCategory.vue'
import WritingContent from '../components/WritingContent.vue'
import { user } from '../session'
import { insertFence } from '../writingBlocks'
import { createExport } from '../writingExport'

const router = useRouter()
const editor = ref(null)
const view = ref('edit')
const languages = [
  ['text', '纯文本'], ['python', 'Python'], ['js', 'JavaScript'], ['ts', 'TypeScript'],
  ['vue', 'Vue'], ['html', 'HTML'], ['css', 'CSS'], ['json', 'JSON'], ['sql', 'SQL'],
  ['java', 'Java'], ['c', 'C'], ['cpp', 'C++'], ['csharp', 'C#'], ['go', 'Go'],
  ['rust', 'Rust'], ['bash', 'Shell'], ['yaml', 'YAML'],
]
const draftKey = 'knowledge-library-writing-' + user.value.uid
const draft = reactive({ title: '', content: '', category: null, personalCategoryId: null })
const categories = ref([])
const personalCategories = ref([])
const visibility = ref('private')
const saving = ref(false)
const saveError = ref('')
const loadingCategories = ref(false)
const categoryError = ref(false)
const storageError = ref(false)
const exporting = ref(false)
const count = computed(() => Array.from(draft.content.replace(/\s/g, '')).length)
const exportDisabled = computed(() => exporting.value || (!count.value && !draft.title.trim()))
const saveLimit = computed(() => {
  if (Array.from(draft.title.trim()).length > 255) return '保存到知识库的标题最多为 255 字。'
  if (Array.from(draft.content.trim()).length > 10000) return '保存到知识库的正文最多为 10000 字。'
  return ''
})
const canSave = computed(() => draft.title.trim() && draft.content.trim() && draft.category
  && !loadingCategories.value && !categoryError.value && !saveLimit.value && !saving.value)

try {
  const saved = JSON.parse(localStorage.getItem(draftKey))
  if (typeof saved?.title === 'string' && typeof saved?.content === 'string') {
    draft.title = saved.title
    draft.content = saved.content
    if (Number.isInteger(saved.personalCategoryId)) draft.personalCategoryId = saved.personalCategoryId
    if (Number.isInteger(saved.category?.cid) && typeof saved.category.name === 'string') {
      draft.category = saved.category
      categories.value = [saved.category]
    }
  }
} catch {
  storageError.value = true
}

watch(draft, () => {
  try {
    if (draft.title || draft.content || draft.category) localStorage.setItem(draftKey, JSON.stringify(draft))
    else localStorage.removeItem(draftKey)
    storageError.value = false
  } catch {
    storageError.value = true
  }
})

async function loadCategories() {
  loadingCategories.value = true
  categoryError.value = false
  try {
    const [{ items }, personal] = await Promise.all([api('/api/categories'), api('/api/personal/categories')])
    categories.value = items.map(({ cid, name }) => ({ cid, name }))
    personalCategories.value = personal.items
    if (!personal.items.some(item => item.id === draft.personalCategoryId)) {
      draft.personalCategoryId = personal.items[0]?.id ?? null
    }
    if (draft.category) {
      const current = categories.value.find(item => item.cid === draft.category.cid)
      if (!current) ElMessage.warning('原知识门类已删除，请重新选择。')
      if (current?.name !== draft.category.name) draft.category = current ?? null
    }
  } catch {
    categoryError.value = true
  } finally {
    loadingCategories.value = false
  }
}

onMounted(loadCategories)

async function insertCode(language) {
  const area = editor.value?.textarea
  if (!area || saving.value) return
  const { content, cursor } = insertFence(draft.content, area.selectionStart, area.selectionEnd, language)
  draft.content = content
  await nextTick()
  area.focus()
  area.setSelectionRange(cursor, cursor)
}

function selectNewCategory({ cid, name }) {
  const category = { cid, name }
  categories.value.push(category)
  draft.category = category
}

async function getPersonalCategoryId() {
  if (draft.personalCategoryId) return draft.personalCategoryId
  const name = '我的资料'
  try {
    const item = await api('/api/personal/categories', { body: { name } })
    personalCategories.value.push(item)
    draft.personalCategoryId = item.id
  } catch (exception) {
    if (exception.status !== 409) throw exception
    const { items } = await api('/api/personal/categories')
    personalCategories.value = items
    draft.personalCategoryId = items.find(item => item.name === name)?.id
    if (!draft.personalCategoryId) throw exception
  }
  return draft.personalCategoryId
}

async function saveKnowledge() {
  if (!canSave.value) return
  saving.value = true
  saveError.value = ''
  const space = visibility.value === 'public' ? 'public' : 'personal'
  try {
    const personalCategoryId = await getPersonalCategoryId()
    await api('/api/knowledge', {
      body: {
        title: draft.title.trim(), content: draft.content.trim(),
        category_id: draft.category.cid, personal_category_id: personalCategoryId,
        visibility: visibility.value,
      },
    })
  } catch (exception) {
    saveError.value = exception.message
    if (exception.status === 404) await loadCategories()
    return
  } finally {
    saving.value = false
  }
  Object.assign(draft, { title: '', content: '', category: null, personalCategoryId: null })
  visibility.value = 'private'
  ElMessage.success(space === 'public' ? '已发布到公共知识库' : '已保存到个人知识库')
  await router.push({ name: 'knowledge', query: { tab: 'library', space } })
}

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
    <div class="page-heading row toolbar">
      <h1><EditPen class="heading-icon" />写作</h1>
      <div class="toolbar">
        <ElDropdown trigger="click" :disabled="exportDisabled" @command="exportDraft">
          <ElButton :icon="Download" :loading="exporting" :disabled="exportDisabled">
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
        <ElButton type="primary" :icon="FolderAdd" :loading="saving" :disabled="!canSave" @click="saveKnowledge">
          {{ visibility === 'public' ? '发布到公共知识库' : '保存到知识库' }}
        </ElButton>
      </div>
    </div>
    <ElAlert v-if="storageError" title="无法读写本地草稿，请在离开前导出文稿。" type="warning" show-icon :closable="false" />
    <ElAlert v-if="saveError" :title="saveError" type="error" show-icon @close="saveError = ''" />
    <ElAlert v-if="saveLimit" :title="saveLimit + ' 仍可导出完整文稿。'" type="warning" :closable="false" show-icon />
    <ElCard shadow="never" class="writing-card">
      <ElInput v-model="draft.title" class="writing-title" size="large" aria-label="标题"
        placeholder="输入文章标题" :readonly="saving" />
      <div class="writing-options">
        <div class="category-field">
          <span>知识门类</span>
          <ElSelect v-model="draft.category" value-key="cid" filterable clearable :value-on-clear="null"
            aria-label="知识门类" placeholder="入库前请选择" :loading="loadingCategories" :disabled="saving"
            no-data-text="暂无知识门类" no-match-text="没有匹配的门类">
            <ElOption v-for="item in categories" :key="item.cid" :value="item" :label="item.name" />
          </ElSelect>
          <NewKnowledgeCategory v-if="user?.role === 'admin'" :disabled="loadingCategories || saving || categoryError"
            @created="selectNewCategory" />
        </div>
        <div class="category-field">
          <span>个人门类</span>
          <ElSelect v-model="draft.personalCategoryId" filterable aria-label="个人门类" placeholder="我的资料"
            :loading="loadingCategories" :disabled="saving || !personalCategories.length">
            <ElOption v-for="item in personalCategories" :key="item.id" :value="item.id" :label="item.name" />
          </ElSelect>
        </div>
        <div class="category-field">
          <span>可见性</span>
          <ElSelect v-model="visibility" aria-label="可见性" :disabled="saving">
            <ElOption value="private" label="私有" />
            <ElOption value="public" label="公开" />
          </ElSelect>
        </div>
      </div>
      <ElAlert v-if="categoryError" type="warning" show-icon :closable="false">
        <template #title>
          知识门类加载失败，仍可继续写作。
          <ElButton link type="primary" @click="loadCategories">重试</ElButton>
        </template>
      </ElAlert>
      <ElAlert v-else-if="!loadingCategories && !categories.length" type="info" :closable="false" show-icon
        :title="user?.role === 'admin' ? '请先新建知识门类，再保存到知识库。' : '请联系管理员创建知识门类后再保存到知识库。'" />
      <div class="row toolbar">
        <ElRadioGroup v-model="view" aria-label="写作视图">
          <ElRadioButton value="edit">编辑</ElRadioButton>
          <ElRadioButton value="split">分屏</ElRadioButton>
          <ElRadioButton value="preview">预览</ElRadioButton>
        </ElRadioGroup>
        <ElDropdown v-if="view !== 'preview'" trigger="click" :max-height="300" :disabled="saving" @command="insertCode">
          <ElButton :icon="Plus" :disabled="saving">
            插入代码块<ElIcon class="el-icon--right"><ArrowDown /></ElIcon>
          </ElButton>
          <template #dropdown>
            <ElDropdownMenu>
              <ElDropdownItem v-for="[value, label] in languages" :key="value" :command="value">
                {{ label }}
              </ElDropdownItem>
            </ElDropdownMenu>
          </template>
        </ElDropdown>
      </div>
      <div class="writing-panes" :class="{ split: view === 'split' }">
        <ElInput v-show="view !== 'preview'" ref="editor" v-model="draft.content" :readonly="saving"
          type="textarea" aria-label="正文" placeholder="开始写作，或通过「插入代码块」添加代码…"
          :rows="16" resize="vertical" />
        <div v-if="view !== 'edit'" class="writing-preview" role="region" aria-label="正文预览">
          <WritingContent v-if="draft.content" :content="draft.content" />
          <span v-else class="muted">输入正文后，这里会显示预览。</span>
        </div>
      </div>
      <div class="row muted">
        <span>{{ count }} 字</span>
        <span v-if="!storageError">草稿自动保存在此浏览器</span>
      </div>
    </ElCard>
  </section>
</template>

<style scoped>
.writing-card :deep(.el-card__body) { display: grid; grid-template-columns: minmax(0, 1fr); gap: 16px; }
.writing-panes { display: grid; grid-template-columns: minmax(0, 1fr); gap: 14px; }
.writing-preview { min-width: 0; min-height: 50dvh; padding: 14px 16px; font-size: 16px; border: 1px solid var(--el-border-color); border-radius: 4px; }
.split .writing-preview { max-height: max(50dvh, 516px); overflow-y: auto; }
@media (min-width: 960px) {
  .writing-panes.split { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
.writing-title :deep(.el-input__inner) { font-size: 18px; font-weight: 600; }
.writing-options { display: flex; gap: 12px 20px; flex-wrap: wrap; }
.category-field { display: flex; align-items: center; gap: 8px; white-space: nowrap; min-width: 0; flex: 1 1 210px; }
.category-field:first-child { flex: 2 1 340px; }
.category-field:last-child { flex: 0 1 164px; }
.category-field .el-select { flex: 1; min-width: 0; }
@media (max-width: 640px) {
  .writing-options .category-field { flex: 1 1 100%; }
}
.writing-card :deep(.el-textarea__inner) {
  min-height: 50dvh;
  tab-size: 4;
  padding: 14px 16px;
  font: 16px/1.9 "Microsoft YaHei", system-ui, sans-serif;
}
</style>
