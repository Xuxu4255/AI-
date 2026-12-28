<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import {
  ElAlert, ElButton, ElCard, ElDialog, ElEmpty, ElForm, ElFormItem, ElInput, ElMessage,
  ElOption, ElPagination, ElSelect, ElTabPane, ElTable, ElTableColumn, ElTabs, ElTag,
} from 'element-plus'
import { Plus, Search } from '@element-plus/icons-vue'
import { api } from '../api'
import Sources from '../components/Sources.vue'
import { preferences, user } from '../session'

const router = useRouter()
const tab = ref('search')
const query = ref('')
const scope = ref(preferences.scope)
const mode = ref(preferences.searchMode)
const sources = ref([])
const searched = ref(false)
const resultScope = ref(scope.value)
const searching = ref(false)
const libraryScope = ref('personal')
const library = ref([])
const page = ref(1)
const count = ref(0)
const personalCategories = ref([])
const publicCategories = ref([])
const editing = ref(false)
const saving = ref(false)
const error = ref('')
const noteError = ref('')
const isAdmin = computed(() => user.value?.role === 'admin')
const categoryDialog = ref(false)
const categorySaving = ref(false)
const categoryError = ref('')
const newestCategoryId = ref(null)
const categoryForm = reactive({ name: '', description: '' })
const form = reactive({ title: '', content: '', personal_category_id: null, category_id: null, visibility: 'private' })
const canSaveNote = computed(() => Boolean(form.title.trim() && form.content.trim() && publicCategories.value.length))
let requestNumber = 0

async function search() {
  if (searching.value || !query.value.trim()) return
  error.value = ''
  searching.value = true
  sources.value = []
  const selected = scope.value
  try {
    const result = await api('/api/ai/search', {
      body: { query: query.value.trim(), mode: mode.value, scope: { space: selected } },
    })
    sources.value = result.sources
    resultScope.value = selected
    searched.value = true
  } catch (exception) {
    error.value = exception.message
    searched.value = false
  } finally {
    searching.value = false
  }
}

async function loadLibrary() {
  const run = ++requestNumber
  try {
    const data = await api('/api/knowledge?space=' + libraryScope.value + '&page=' + page.value)
    if (run === requestNumber) {
      library.value = data.items
      count.value = data.count
    }
  } catch (exception) {
    if (run === requestNumber) error.value = exception.message
  }
}

async function newNote() {
  noteError.value = ''
  try {
    const [personalResponse, publicResponse] = await Promise.all([
      api('/api/personal/categories'), api('/api/categories'),
    ])
    personalCategories.value = personalResponse.items
    publicCategories.value = publicResponse.items
    const category = publicCategories.value.find((item) => item.cid === newestCategoryId.value)
    Object.assign(form, {
      title: '', content: '', personal_category_id: personalCategories.value[0]?.id ?? null,
      category_id: category?.cid ?? publicCategories.value[0]?.cid ?? null, visibility: 'private',
    })
    editing.value = true
  } catch (exception) {
    error.value = exception.message
  }
}

function newCategory() {
  Object.assign(categoryForm, { name: '', description: '' })
  categoryError.value = ''
  categoryDialog.value = true
}

async function saveCategory() {
  if (!isAdmin.value || categorySaving.value || !categoryForm.name.trim()) return
  categorySaving.value = true
  categoryError.value = ''
  try {
    const result = await api('/api/categories', {
      body: { name: categoryForm.name.trim(), description: categoryForm.description.trim() || null },
    })
    newestCategoryId.value = result.category.cid
    categoryDialog.value = false
    ElMessage.success('知识门类已创建')
  } catch (exception) {
    categoryError.value = exception.message
  } finally {
    categorySaving.value = false
  }
}

async function saveNote() {
  if (!canSaveNote.value || saving.value) return
  saving.value = true
  noteError.value = ''
  try {
    let personalCategoryId = form.personal_category_id
    if (!personalCategoryId) {
      try {
        personalCategoryId = (await api('/api/personal/categories', { body: { name: '我的资料' } })).id
      } catch (exception) {
        if (exception.status !== 409) throw exception
        personalCategoryId = (await api('/api/personal/categories')).items.find((item) => item.name === '我的资料')?.id
        if (!personalCategoryId) throw exception
      }
    }
    await api('/api/knowledge', {
      body: { ...form, title: form.title.trim(), content: form.content.trim(), personal_category_id: personalCategoryId },
    })
    editing.value = false
    tab.value = 'library'
    libraryScope.value = form.visibility === 'public' ? 'public' : 'personal'
    page.value = 1
    await loadLibrary()
  } catch (exception) {
    noteError.value = exception.message
  } finally {
    saving.value = false
  }
}

function ask(id, title, space) {
  router.push({ name: 'qa', query: { knowledge: id, title, scope: space } })
}

watch(page, loadLibrary)
watch(libraryScope, () => {
  if (page.value === 1) loadLibrary()
  else page.value = 1
})
onMounted(loadLibrary)
</script>

<template>
  <section class="page">
    <div class="page-heading row toolbar">
      <h1>知识检索</h1>
      <div class="toolbar">
        <ElButton v-if="isAdmin" :icon="Plus" @click="newCategory">新建知识门类</ElButton>
        <ElButton type="primary" :icon="Plus" @click="newNote">添加知识</ElButton>
      </div>
    </div>
    <ElAlert v-if="error" :title="error" type="error" show-icon @close="error = ''" />
    <ElCard shadow="never">
      <ElTabs v-model="tab">
        <ElTabPane label="检索资料" name="search">
          <ElForm label-position="top" @submit.prevent="search">
            <div class="toolbar">
              <ElFormItem label="查询内容" class="grow"><ElInput v-model="query" maxlength="500" clearable /></ElFormItem>
              <ElFormItem label="资料范围"><ElSelect v-model="scope"><ElOption value="personal" label="个人知识" /><ElOption value="public" label="公共知识" /></ElSelect></ElFormItem>
              <ElFormItem label="匹配方式"><ElSelect v-model="mode"><ElOption value="semantic" label="语义检索" /><ElOption value="keyword" label="关键词" /></ElSelect></ElFormItem>
              <ElButton type="primary" native-type="submit" :icon="Search" :loading="searching" :disabled="!query.trim()">检索</ElButton>
            </div>
          </ElForm>
          <ElEmpty v-if="searched && !sources.length" description="没有找到匹配的资料" :image-size="72" />
          <article v-for="source in sources" :key="source.knowledge_id + ':' + source.position" class="result">
            <div class="row"><h2>{{ source.title }}</h2><ElButton text type="primary" @click="ask(source.knowledge_id, source.title, resultScope)">基于资料提问</ElButton></div>
            <p>{{ source.excerpt }}</p>
            <Sources v-if="source.origins?.length" :items="[source]" />
          </article>
        </ElTabPane>
        <ElTabPane label="知识库" name="library" lazy>
          <ElSelect v-model="libraryScope" class="table-filter" aria-label="知识库范围">
            <ElOption value="personal" label="个人知识" /><ElOption value="public" label="公共知识" />
          </ElSelect>
          <ElTable :data="library" row-key="kid" empty-text="暂无资料">
            <ElTableColumn prop="title" label="标题" min-width="140" />
            <ElTableColumn prop="summary" label="摘要" min-width="150" show-overflow-tooltip />
            <ElTableColumn label="可见性" width="86"><template #default="{ row }"><ElTag effect="plain">{{ row.visibility === 'public' ? '公开' : '私有' }}</ElTag></template></ElTableColumn>
            <ElTableColumn label="操作" width="110"><template #default="{ row }"><ElButton text type="primary" @click="ask(row.kid, row.title, libraryScope)">提问</ElButton></template></ElTableColumn>
          </ElTable>
          <ElPagination v-if="count > 20" v-model:current-page="page" :total="count" :page-size="20" layout="prev, pager, next" />
        </ElTabPane>
      </ElTabs>
    </ElCard>
    <ElDialog v-if="isAdmin" v-model="categoryDialog" title="新建知识门类" width="min(480px, 92vw)">
      <ElForm label-position="top" @submit.prevent="saveCategory">
        <ElFormItem label="门类名称" required>
          <ElInput v-model="categoryForm.name" maxlength="100" />
        </ElFormItem>
        <ElFormItem label="门类说明">
          <ElInput v-model="categoryForm.description" type="textarea" :rows="3" maxlength="1000" />
        </ElFormItem>
        <ElAlert v-if="categoryError" :title="categoryError" type="error" :closable="false" show-icon />
        <div class="toolbar">
          <ElButton :disabled="categorySaving" @click="categoryDialog = false">取消</ElButton>
          <ElButton type="primary" native-type="submit" :loading="categorySaving"
            :disabled="!categoryForm.name.trim()">创建门类</ElButton>
        </div>
      </ElForm>
    </ElDialog>
    <ElDialog v-model="editing" title="添加知识" width="min(560px, 92vw)">
      <ElForm label-position="top" @submit.prevent="saveNote">
        <ElFormItem label="标题"><ElInput v-model="form.title" maxlength="255" /></ElFormItem>
        <ElFormItem label="正文"><ElInput v-model="form.content" type="textarea" :rows="5" maxlength="10000" /></ElFormItem>
        <div class="toolbar">
          <ElFormItem label="个人门类"><ElSelect v-model="form.personal_category_id" placeholder="我的资料"><ElOption v-for="item in personalCategories" :key="item.id" :value="item.id" :label="item.name" /></ElSelect></ElFormItem>
          <ElFormItem label="知识分类"><ElSelect v-model="form.category_id"><ElOption v-for="item in publicCategories" :key="item.cid" :value="item.cid" :label="item.name" /></ElSelect></ElFormItem>
          <ElFormItem label="可见性"><ElSelect v-model="form.visibility"><ElOption value="private" label="私有" /><ElOption value="public" label="公开" /></ElSelect></ElFormItem>
        </div>
        <ElAlert v-if="noteError" :title="noteError" type="error" show-icon />
        <ElButton type="primary" native-type="submit" :loading="saving" :disabled="!canSaveNote">保存知识</ElButton>
      </ElForm>
    </ElDialog>
  </section>
</template>
