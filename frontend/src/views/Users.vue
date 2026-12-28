<script setup>
import { computed, onMounted, ref } from 'vue'
import { ElAlert, ElButton, ElCard, ElInput, ElPagination, ElTable, ElTableColumn, ElTag } from 'element-plus'
import { Search } from '@element-plus/icons-vue'
import { api } from '../api'
import { user } from '../session'

const isAdmin = computed(() => user.value?.role === 'admin')
const items = ref([])
const query = ref('')
const filter = ref('')
const page = ref(1)
const total = ref(0)
const error = ref('')
const rows = computed(() => isAdmin.value ? items.value : user.value ? [user.value] : [])
let pending = 0

async function load() {
  if (!isAdmin.value) return
  const run = ++pending
  error.value = ''
  try {
    const params = new URLSearchParams({ q: filter.value, page: String(page.value) })
    const result = await api('/api/users?' + params)
    if (run !== pending) return
    items.value = result.items
    total.value = result.count
  } catch (exception) {
    if (run === pending) error.value = exception.message
  }
}

function search() {
  page.value = 1
  filter.value = query.value.trim()
  load()
}

onMounted(load)
</script>

<template>
  <section class="page">
    <div class="page-heading"><h1>用户管理</h1></div>
    <ElAlert v-if="error" :title="error" type="error" show-icon />
    <ElCard shadow="never">
      <form v-if="isAdmin" class="toolbar user-search" @submit.prevent="search">
        <ElInput v-model="query" aria-label="搜索账号或邮箱" placeholder="搜索账号或邮箱" clearable />
        <ElButton type="primary" :icon="Search" native-type="submit">查询</ElButton>
      </form>
      <ElTable :data="rows" row-key="uid">
        <ElTableColumn prop="username" label="账号" min-width="130" />
        <ElTableColumn prop="email" label="邮箱" min-width="180" />
        <ElTableColumn label="角色" width="105"><template #default="{ row }"><ElTag :type="row.role === 'admin' ? 'primary' : 'info'" effect="plain">{{ row.role === 'admin' ? '管理员' : '普通用户' }}</ElTag></template></ElTableColumn>
      </ElTable>
      <ElPagination v-if="isAdmin && total > 20" v-model:current-page="page" :total="total" :page-size="20" layout="prev, pager, next" @current-change="load" />
    </ElCard>
  </section>
</template>
