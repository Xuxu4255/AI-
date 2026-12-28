<script setup>
import { computed, nextTick, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import {
  ElAlert,
  ElButton,
  ElCard,
  ElDialog,
  ElDropdown,
  ElDropdownItem,
  ElDropdownMenu,
  ElIcon,
  ElInput,
  ElMessage,
  ElOption,
  ElRadioButton,
  ElRadioGroup,
  ElSelect,
} from 'element-plus'
import {
  ArrowDown,
  Download,
  EditPen,
  FolderAdd,
  FullScreen,
  ScaleToOriginal,
  MagicStick,
  Plus,
} from '@element-plus/icons-vue'
import { theme } from '../theme'
import { api } from '../api'
import NewKnowledgeCategory from '../components/NewKnowledgeCategory.vue'
import WritingContent from '../components/WritingContent.vue'
import { user } from '../session'
import WritingAssistant from '../components/writing/WritingAssistant.vue'
import WritingEditor from '../components/writing/WritingEditor.vue'
import WritingInserts from '../components/writing/WritingInserts.vue'
import { useWritingAgent } from '../composables/useWritingAgent'
import { useWritingSurface } from '../composables/useWritingSurface'
import { createExport } from '../writingExport'

const router = useRouter()
const editor = ref(null)
const view = ref('edit')
const position = ref({ line: 1, column: 1 })
const languages = [
  ['text', '纯文本'],
  ['python', 'Python'],
  ['js', 'JavaScript'],
  ['ts', 'TypeScript'],
  ['vue', 'Vue'],
  ['html', 'HTML'],
  ['css', 'CSS'],
  ['json', 'JSON'],
  ['sql', 'SQL'],
  ['java', 'Java'],
  ['c', 'C'],
  ['cpp', 'C++'],
  ['csharp', 'C#'],
  ['go', 'Go'],
  ['rust', 'Rust'],
  ['bash', 'Shell'],
  ['yaml', 'YAML'],
]
const draftKey = 'knowledge-library-writing-' + user.value.uid
const draft = reactive({ title: '', content: '', category: null, personalCategoryId: null })
const categories = ref([])
const personalCategories = ref([])
const visibility = ref('private')
const saving = ref(false)
const agent = useWritingAgent(draft, editor, view, saving)
const inserting = ref(false)
async function insertStructure(source) {
  if (agent.locked) return
  const index = editor.value.insertBlock(source)
  view.value = 'split'
  await nextTick()
  const preview = panes.value?.querySelector('.writing-preview')
  const block = preview?.querySelectorAll('.writing-structure')[index]
  if (block)
    preview.scrollTop +=
      block.getBoundingClientRect().top - preview.getBoundingClientRect().top - 16
}
const {
  surface,
  panes,
  expanded,
  placeholderHeight,
  paneHeight,
  atEdge,
  enterFullscreen,
  leaveFullscreen,
  startResize,
  moveResize,
  endResize,
  stepHeight,
} = useWritingSurface(() => inserting.value || agent.editingIndex !== null)
watch(
  expanded,
  (active) => {
    if (active && view.value !== 'preview') editor.value.focus()
  },
  { flush: 'post' },
)
const assistantOpen = ref(false)
const sidebarWidth = ref(360)
const selected = computed(
  () => Array.from(draft.content.slice(agent.selection.start, agent.selection.end)).length,
)
function resize(event) {
  const handle = event.currentTarget
  handle.setPointerCapture(event.pointerId)
  const width = sidebarWidth.value
  handle.onpointermove = (e) => {
    sidebarWidth.value = Math.min(560, Math.max(300, width + event.clientX - e.clientX))
  }
  handle.onlostpointercapture = () => {
    handle.onpointermove = null
  }
}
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
const canSave = computed(
  () =>
    draft.title.trim() &&
    draft.content.trim() &&
    draft.category &&
    !loadingCategories.value &&
    !categoryError.value &&
    !saveLimit.value &&
    !agent.busy,
)

try {
  const saved = JSON.parse(localStorage.getItem(draftKey))
  if (typeof saved?.title === 'string' && typeof saved?.content === 'string') {
    draft.title = saved.title
    draft.content = saved.content
    if (Number.isInteger(saved.personalCategoryId))
      draft.personalCategoryId = saved.personalCategoryId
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
    if (draft.title || draft.content || draft.category)
      localStorage.setItem(draftKey, JSON.stringify(draft))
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
    const [{ items }, personal] = await Promise.all([
      api('/api/categories'),
      api('/api/personal/categories'),
    ])
    categories.value = items.map(({ cid, name }) => ({ cid, name }))
    personalCategories.value = personal.items
    if (!personal.items.some((item) => item.id === draft.personalCategoryId)) {
      draft.personalCategoryId = personal.items[0]?.id ?? null
    }
    if (draft.category) {
      const current = categories.value.find((item) => item.cid === draft.category.cid)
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
    draft.personalCategoryId = items.find((item) => item.name === name)?.id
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
        title: draft.title.trim(),
        content: draft.content.trim(),
        category_id: draft.category.cid,
        personal_category_id: personalCategoryId,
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
  <section class="page writing-page">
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
        <ElButton
          v-if="!expanded"
          :type="assistantOpen ? 'primary' : 'default'"
          plain
          :icon="MagicStick"
          :aria-expanded="assistantOpen"
          @click="assistantOpen = !assistantOpen"
          >AI 助手</ElButton
        >
        <ElButton
          type="primary"
          :icon="FolderAdd"
          :loading="saving"
          :disabled="!canSave"
          @click="saveKnowledge"
        >
          {{ visibility === 'public' ? '发布到公共知识库' : '保存到知识库' }}
        </ElButton>
      </div>
    </div>
    <ElAlert
      v-if="storageError"
      title="无法读写本地草稿，请在离开前导出文稿。"
      type="warning"
      show-icon
      :closable="false"
    />
    <ElAlert v-if="saveError" :title="saveError" type="error" show-icon @close="saveError = ''" />
    <ElAlert
      v-if="saveLimit"
      :title="saveLimit + ' 仍可导出完整文稿。'"
      type="warning"
      :closable="false"
      show-icon
    />
    <div :style="{ height: placeholderHeight }">
      <div
        ref="surface"
        class="writing-layout"
        tabindex="-1"
        role="region"
        aria-label="写作编辑器"
        :class="{ opened: assistantOpen, expanded }"
        :style="{ '--assistant-width': sidebarWidth + 'px' }"
      >
        <ElCard shadow="never" class="writing-card">
          <div v-show="!expanded" class="writing-fields">
            <ElInput
              v-model="draft.title"
              class="writing-title"
              size="large"
              aria-label="标题"
              placeholder="输入文章标题"
              :readonly="agent.locked"
            />
            <div class="writing-options">
              <div class="category-field">
                <span>知识门类</span>
                <ElSelect
                  v-model="draft.category"
                  value-key="cid"
                  filterable
                  clearable
                  :value-on-clear="null"
                  aria-label="知识门类"
                  placeholder="入库前请选择"
                  :loading="loadingCategories"
                  :disabled="agent.locked"
                  no-data-text="暂无知识门类"
                  no-match-text="没有匹配的门类"
                >
                  <ElOption
                    v-for="item in categories"
                    :key="item.cid"
                    :value="item"
                    :label="item.name"
                  />
                </ElSelect>
                <NewKnowledgeCategory
                  v-if="user?.role === 'admin'"
                  :disabled="loadingCategories || agent.locked || categoryError"
                  @created="selectNewCategory"
                />
              </div>
              <div class="category-field">
                <span>个人门类</span>
                <ElSelect
                  v-model="draft.personalCategoryId"
                  filterable
                  aria-label="个人门类"
                  placeholder="我的资料"
                  :loading="loadingCategories"
                  :disabled="agent.locked || !personalCategories.length"
                >
                  <ElOption
                    v-for="item in personalCategories"
                    :key="item.id"
                    :value="item.id"
                    :label="item.name"
                  />
                </ElSelect>
              </div>
              <div class="category-field">
                <span>可见性</span>
                <ElSelect v-model="visibility" aria-label="可见性" :disabled="agent.locked">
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
            <ElAlert
              v-else-if="!loadingCategories && !categories.length"
              type="info"
              :closable="false"
              show-icon
              :title="
                user?.role === 'admin'
                  ? '请先新建知识门类，再保存到知识库。'
                  : '请联系管理员创建知识门类后再保存到知识库。'
              "
            />
          </div>
          <div class="editor-surface">
            <div class="toolbar editor-toolbar">
              <ElRadioGroup v-model="view" aria-label="写作视图">
                <ElRadioButton value="edit">编辑</ElRadioButton>
                <ElRadioButton value="split">分屏</ElRadioButton>
                <ElRadioButton value="preview" :disabled="!!agent.items.length">预览</ElRadioButton>
              </ElRadioGroup>
              <ElButton v-if="agent.lastRound" text :disabled="agent.busy" @click="agent.undoRound"
                >撤销本轮 AI 修改</ElButton
              >
              <ElDropdown
                v-if="view !== 'preview'"
                trigger="click"
                :teleported="!expanded"
                :max-height="300"
                :disabled="agent.locked"
                @command="editor.insertCode($event)"
              >
                <ElButton :icon="Plus" :disabled="agent.locked">
                  插入代码块<ElIcon class="el-icon--right"><ArrowDown /></ElIcon>
                </ElButton>
                <template #dropdown>
                  <ElDropdownMenu>
                    <ElDropdownItem
                      v-for="[value, label] in languages"
                      :key="value"
                      :command="value"
                    >
                      {{ label }}
                    </ElDropdownItem>
                  </ElDropdownMenu>
                </template>
              </ElDropdown>
              <WritingInserts
                v-if="view !== 'preview'"
                v-model="inserting"
                :disabled="agent.locked"
                @insert="insertStructure"
              />
              <ElButton
                v-if="expanded"
                :type="assistantOpen ? 'primary' : 'default'"
                plain
                :icon="MagicStick"
                :aria-expanded="assistantOpen"
                @click="assistantOpen = !assistantOpen"
                >AI 助手</ElButton
              >
              <ElButton
                :icon="expanded ? ScaleToOriginal : FullScreen"
                :aria-pressed="expanded"
                :title="expanded ? '退出全屏 (Esc)' : '全屏写作'"
                @click="expanded ? leaveFullscreen() : enterFullscreen()"
              >
                {{ expanded ? '退出全屏' : '全屏' }}
              </ElButton>
            </div>
            <div v-if="agent.items.length" class="toolbar review-tools">
              <span>修改 {{ agent.active + 1 }} / {{ agent.items.length }}</span>
              <ElButton link @click="agent.jump(agent.active - 1)">上一处</ElButton>
              <ElButton link @click="agent.jump(agent.active + 1)">下一处</ElButton>
              <ElButton size="small" :disabled="agent.running" @click="agent.review('reject')"
                >全部拒绝</ElButton
              >
              <ElButton
                size="small"
                type="primary"
                :disabled="agent.running"
                @click="agent.review('accept')"
                >全部接受</ElButton
              >
            </div>
            <div
              ref="panes"
              class="writing-panes"
              :class="{ split: view === 'split', preview: view === 'preview' }"
              :style="{ '--pane-height': paneHeight || undefined }"
            >
              <WritingEditor
                v-show="view !== 'preview'"
                ref="editor"
                v-model="draft.content"
                :dark="theme === 'dark'"
                :locked="agent.locked"
                :suggestions="agent.items"
                :active="agent.active"
                :generating="agent.running"
                @selection="agent.selection = $event"
                @position="position = $event"
                @review="agent.review"
              />
              <div
                v-if="view !== 'edit'"
                class="writing-preview"
                role="region"
                aria-label="正文预览"
              >
                <WritingContent v-if="draft.content" :content="draft.content" />
                <span v-else class="muted">输入正文后，这里会显示预览。</span>
              </div>
            </div>
            <div
              v-if="!expanded && view !== 'preview'"
              class="height-handle"
              :class="{ 'at-edge': atEdge }"
              role="separator"
              aria-orientation="horizontal"
              aria-label="调整编辑区高度"
              tabindex="0"
              title="上下拖动调整高度，拖到窗口底边全屏，双击恢复默认高度"
              @pointerdown.prevent="startResize"
              @pointermove="moveResize"
              @pointerup="endResize"
              @lostpointercapture="endResize"
              @pointercancel="endResize"
              @keydown.up.prevent="stepHeight(-32)"
              @keydown.down.prevent="stepHeight(32)"
              @dblclick="paneHeight = ''"
            >
              <span v-if="atEdge">松开进入全屏</span>
            </div>
            <div class="row editor-status">
              <div class="toolbar">
                <span class="format-label">Markdown</span>
                <span v-if="view !== 'preview'"
                  >行 {{ position.line }}，列 {{ position.column }}</span
                >
                <span>{{ count }} 字</span>
              </div>
              <ElButton
                v-if="agent.running && !assistantOpen"
                size="small"
                type="danger"
                plain
                @click="agent.stop"
                >停止生成</ElButton
              >
              <span v-if="!storageError" class="draft-status">草稿自动保存在此浏览器</span>
            </div>
            <ElDialog
              :model-value="agent.editingIndex !== null"
              title="编辑修改建议"
              width="min(640px, 92vw)"
              @close="agent.editingIndex = null"
            >
              <ElInput
                v-model="agent.suggestionText"
                type="textarea"
                :rows="9"
                aria-label="修改建议"
              />
              <template #footer>
                <ElButton @click="agent.editingIndex = null">取消</ElButton>
                <ElButton type="primary" @click="agent.acceptEdited">接受修改</ElButton>
              </template>
            </ElDialog>
          </div>
        </ElCard>
        <div
          v-show="assistantOpen"
          class="resize-handle"
          title="拖动调整宽度"
          @pointerdown="resize"
        ></div>
        <WritingAssistant
          v-show="assistantOpen"
          :agent="agent"
          :selected="selected"
          @close="assistantOpen = false"
        />
      </div>
    </div>
  </section>
</template>

<style scoped>
.writing-page {
  max-width: none;
  grid-template-columns: minmax(0, 1fr);
}
.editor-status {
  flex-wrap: wrap;
  color: var(--writing-muted, #586678);
  font-size: 13px;
  font-variant-numeric: tabular-nums;
}
.format-label {
  font-family: Consolas, monospace;
  font-weight: 600;
  color: var(--writing-accent, #245b9f);
}
.draft-status::before {
  content: '';
  display: inline-block;
  vertical-align: 2px;
  margin-right: 7px;
  width: 7px;
  height: 7px;
  background: var(--writing-saved, #19815c);
  border-radius: 50%;
}
.writing-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  align-items: start;
  outline: none;
}
.writing-layout.opened {
  grid-template-columns: minmax(0, 1fr) 14px min(var(--assistant-width), 43%);
}
.resize-handle {
  cursor: col-resize;
  touch-action: none;
  align-self: stretch;
  background: linear-gradient(#c5ceda, #c5ceda) center / 3px 40px no-repeat;
}
.review-tools {
  background: var(--el-color-primary-light-9);
  border-radius: 5px;
  padding: 8px 12px;
}
.review-tools .el-button {
  margin: 0;
}
@media (max-width: 1040px) {
  .writing-layout.opened:not(.expanded) {
    grid-template-columns: minmax(0, 1fr);
    gap: 14px;
  }
  .writing-layout:not(.expanded) .resize-handle {
    display: none;
  }
  .writing-layout:not(.expanded) .assistant-panel {
    position: static;
    grid-row: 1;
    height: 470px;
  }
}
.writing-fields,
.writing-card :deep(.el-card__body) {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 16px;
}
.editor-surface {
  display: flex;
  flex-direction: column;
  min-width: 0;
  gap: 14px;
}
.editor-toolbar .el-radio-group {
  margin-right: auto;
}
.editor-toolbar .el-button + .el-button {
  margin-left: 0;
}
:global(html:has(.writing-layout.expanded)) {
  overflow: hidden;
}
.writing-layout.expanded {
  position: fixed;
  inset: 0;
  z-index: 1900;
  align-items: stretch;
  grid-template-rows: minmax(0, 1fr);
  padding: clamp(10px, 1.5vw, 24px);
  background: var(--el-bg-color);
  overflow: auto;
  overscroll-behavior: contain;
}
.expanded .writing-card,
.expanded .writing-card :deep(.el-card__body) {
  display: contents;
}
.expanded .assistant-panel {
  position: static;
  height: auto;
  min-height: 0;
  overflow: auto;
}
.expanded .writing-panes {
  flex: 1;
  min-height: 100px;
  grid-auto-rows: minmax(0, 1fr);
}
.height-handle {
  display: grid;
  place-items: center;
  height: 24px;
  margin-block: -12px;
  cursor: ns-resize;
  touch-action: none;
  user-select: none;
  position: relative;
}
.height-handle::before {
  content: '';
  width: 52px;
  height: 4px;
  border-radius: 4px;
  background: var(--el-text-color-placeholder);
}
.height-handle:is(:hover, :focus-visible, :active, .at-edge)::before {
  background: var(--el-color-primary);
}
.height-handle span {
  position: absolute;
  bottom: 100%;
  padding: 4px 12px;
  border-radius: 6px;
  background: var(--el-color-primary);
  color: var(--el-bg-color);
  pointer-events: none;
}
.writing-panes {
  display: grid;
  grid-auto-rows: var(--pane-height, max(420px, 55dvh));
  grid-template-columns: minmax(0, 1fr);
  gap: 14px;
}
.writing-preview {
  background: var(--writing-canvas, white);
  min-width: 0;
  min-height: 0;
  overflow: auto;
  padding: 14px 16px;
  font-size: 16px;
  border: 1px solid var(--el-border-color);
  border-radius: 4px;
}
.writing-layout:not(.expanded) .writing-panes.preview {
  grid-auto-rows: minmax(50dvh, auto);
}
@media (max-width: 800px) {
  .writing-layout.expanded.opened {
    grid-template-columns: minmax(0, 1fr);
    grid-template-rows: minmax(300px, 1fr) max(360px, 45dvh);
    gap: 12px;
  }
  .expanded .resize-handle {
    display: none;
  }
}
@media (min-width: 960px) and (max-width: 1040px) {
  .writing-layout.opened.expanded .writing-panes.split {
    grid-template-columns: minmax(0, 1fr);
  }
}
@media (min-width: 1041px) and (max-width: 1350px) {
  .writing-layout.opened .writing-panes.split {
    grid-template-columns: minmax(0, 1fr);
  }
}
@media (min-width: 960px) {
  .writing-panes.split {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
.writing-title :deep(.el-input__inner) {
  font-size: 18px;
  font-weight: 600;
}
.writing-options {
  display: flex;
  gap: 12px 20px;
  flex-wrap: wrap;
}
.category-field {
  display: flex;
  align-items: center;
  gap: 8px;
  white-space: nowrap;
  min-width: 0;
  flex: 1 1 210px;
}
.category-field:first-child {
  flex: 2 1 340px;
}
.category-field:last-child {
  flex: 0 1 164px;
}
.category-field .el-select {
  flex: 1;
  min-width: 0;
}
@media (max-width: 640px) {
  .writing-options .category-field {
    flex: 1 1 100%;
  }
}
</style>
