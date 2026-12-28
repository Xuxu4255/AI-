<script setup>
import { reactive, ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { ElAlert, ElButton, ElForm, ElFormItem, ElInput } from 'element-plus'
import { Lock, Message, User } from '@element-plus/icons-vue'
import { api, setToken } from '../api'
import ThemePicker from '../components/ThemePicker.vue'

const props = defineProps({ register: Boolean })
const router = useRouter()
const route = useRoute()
const form = reactive({ username: '', email: '', password: '' })
const loading = ref(false)
const error = ref('')

async function submit() {
  if (loading.value) return
  error.value = ''
  if (!form.username.trim() || !form.password || (props.register && (!form.email || form.password.length < 8))) {
    error.value = props.register ? '请填写账号、邮箱和至少 8 位的密码。' : '请输入账号和密码。'
    return
  }
  loading.value = true
  try {
    const credentials = { username: form.username.trim(), password: form.password }
    if (props.register) await api('/api/register', { body: { ...credentials, email: form.email.trim() } })
    const result = await api('/api/auth/login', { body: credentials })
    setToken(result.access_token)
    const next = route.query.next
    await router.replace(typeof next === 'string' && next.startsWith('/manager/') ? next : { name: 'qa' })
  } catch (exception) {
    error.value = exception.message
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <main class="login-container">
    <ThemePicker />
    <section class="login-box">
      <div class="login-heading">
        <h1>智能知识库问答管理系统</h1>
        <p v-if="register" class="muted">创建账号</p>
      </div>
      <ElForm label-position="top" @submit.prevent="submit">
        <ElFormItem label="账号">
          <ElInput v-model="form.username" :prefix-icon="User" autocomplete="username" maxlength="50" />
        </ElFormItem>
        <ElFormItem v-if="register" label="邮箱">
          <ElInput v-model="form.email" type="email" :prefix-icon="Message" autocomplete="email" />
        </ElFormItem>
        <ElFormItem label="密码">
          <ElInput v-model="form.password" type="password" :prefix-icon="Lock"
            :autocomplete="register ? 'new-password' : 'current-password'" show-password />
        </ElFormItem>
        <ElAlert v-if="error" :title="error" type="error" :closable="false" show-icon />
        <ElButton class="full-width" native-type="submit" type="primary" size="large" :loading="loading">
          {{ register ? '注册并登录' : '登录' }}
        </ElButton>
      </ElForm>
      <RouterLink :to="{ name: register ? 'login' : 'register', query: route.query }">
        {{ register ? '返回登录' : '注册账号' }}
      </RouterLink>
    </section>
  </main>
</template>
