<script setup>
import { onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  ElAlert, ElButton, ElCard, ElDialog, ElEmpty, ElForm, ElFormItem, ElInput,
  ElOption, ElPagination, ElSelect, ElTabPane, ElTable, ElTableColumn, ElTabs, ElTag,
} from 'element-plus'
import { Search } from '@element-plus/icons-vue'
import { api } from '../api'
import Sources from '../components/Sources.vue'
import WritingContent from '../components/WritingContent.vue'
import { preferences } from '../session'

const router = useRouter()
const route = useRoute()
const tab = ref(route.query.tab === 'library' ? 'library' : 'search')
const query = ref('')
const scope = ref(preferences.scope)
const mode = ref(preferences.searchMode)
const sources = ref([])
const searched = ref(false)
const resultScope = ref(scope.value)
const searching = ref(false)
const libraryScope = ref(route.query.space === 'public' ? 'public' : 'personal')
const library = ref([])
const page = ref(1)
const count = ref(0)
const error = ref('')
const detail = ref(null)
const showDetail = ref(false)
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

async function readNote(id) {
  try {
    detail.value = await api('/api/knowledge/' + id)
    showDetail.value = true
  } catch (exception) {
    error.value = exception.message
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
    <div class="page-heading"><h1>知识检索</h1></div>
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
            <ElTableColumn label="标题" min-width="140">
              <template #default="{ row }">
                <ElButton link type="primary" class="note-title" @click="readNote(row.kid)">{{ row.title }}</ElButton>
              </template>
            </ElTableColumn>
            <ElTableColumn prop="summary" label="摘要" min-width="150" show-overflow-tooltip />
            <ElTableColumn label="可见性" width="86"><template #default="{ row }"><ElTag effect="plain">{{ row.visibility === 'public' ? '公开' : '私有' }}</ElTag></template></ElTableColumn>
            <ElTableColumn label="操作" width="110"><template #default="{ row }"><ElButton text type="primary" @click="ask(row.kid, row.title, libraryScope)">提问</ElButton></template></ElTableColumn>
          </ElTable>
          <ElPagination v-if="count > 20" v-model:current-page="page" :total="count" :page-size="20" layout="prev, pager, next" />
        </ElTabPane>
      </ElTabs>
    </ElCard>
    <ElDialog v-model="showDetail" :title="detail?.title" width="min(760px, 92vw)">
      <WritingContent :content="detail?.content" />
    </ElDialog>
  </section>
</template>

<style scoped>
.note-title { white-space: normal; text-align: left; overflow-wrap: anywhere; }
</style>
