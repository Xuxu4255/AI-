<script setup>
import { onMounted, onUnmounted, ref } from 'vue'
import { RouterView, useRoute, useRouter } from 'vue-router'
import {
  ElAlert, ElAside, ElContainer, ElDropdown, ElDropdownItem, ElDropdownMenu,
  ElHeader, ElIcon, ElMain, ElMenu, ElMenuItem,
} from 'element-plus'
import { ArrowDown, ChatDotRound, EditPen, Notebook, Reading, Search, Setting, User } from '@element-plus/icons-vue'
import { api } from '../api'
import ThemePicker from '../components/ThemePicker.vue'
import { clearSession, refreshModel, user } from '../session'

const route = useRoute()
const router = useRouter()
const error = ref('')
const entries = [
  { path: '/manager/qa', title: 'AI 问答', icon: ChatDotRound },
  { path: '/manager/quiz', title: 'AI 出题', icon: Notebook },
  { path: '/manager/writing', title: '写作', icon: EditPen },
  { path: '/manager/knowledge', title: '知识检索', icon: Search },
  { path: '/manager/users', title: '用户管理', icon: User },
  { path: '/manager/settings', title: '设置', icon: Setting },
]

async function returnToLogin() {
  clearSession()
  await router.replace({ name: 'login' })
}

async function logout() {
  try {
    await api('/api/logout', { method: 'POST' })
  } catch {
    // Clear local credentials even if the server session is already gone.
  } finally {
    await returnToLogin()
  }
}

onMounted(async () => {
  window.addEventListener('session-expired', returnToLogin)
  try {
    user.value = await api('/api/auth/me')
    await refreshModel()
  } catch (exception) {
    if (exception.status === 401) await returnToLogin()
    else error.value = exception.message
  }
})

onUnmounted(() => window.removeEventListener('session-expired', returnToLogin))
</script>

<template>
  <ElContainer class="workspace-shell">
    <ElHeader class="workspace-header">
      <div class="workspace-brand"><span class="brand-icon"><ElIcon><Reading /></ElIcon></span>智能知识库问答管理系统</div>
      <div class="header-actions">
        <ThemePicker />
        <ElDropdown v-if="user" trigger="click" @command="logout">
          <button class="account-button" type="button" :aria-label="user.username + ' 的账号菜单'">
            <span class="account-avatar" aria-hidden="true">{{ user.username.charAt(0).toUpperCase() }}</span>
            <span>{{ user.username }}</span>
            <ElIcon><ArrowDown /></ElIcon>
          </button>
          <template #dropdown>
            <ElDropdownMenu><ElDropdownItem command="logout">退出登录</ElDropdownItem></ElDropdownMenu>
          </template>
        </ElDropdown>
      </div>
    </ElHeader>
    <ElContainer class="workspace-body">
      <ElAside class="workspace-aside" width="220px">
        <nav aria-label="工作区菜单">
          <ElMenu router :default-active="route.path" class="workspace-menu">
            <ElMenuItem v-for="item in entries" :key="item.path" :index="item.path">
              <ElIcon><component :is="item.icon" /></ElIcon>
              <span>{{ item.title }}</span>
            </ElMenuItem>
          </ElMenu>
        </nav>
      </ElAside>
      <ElMain class="workspace-main">
        <ElAlert v-if="error" :title="error" type="error" show-icon />
        <RouterView v-if="user" :key="route.name" />
      </ElMain>
    </ElContainer>
  </ElContainer>
</template>
