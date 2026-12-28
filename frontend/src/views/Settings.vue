<script setup>
import { reactive, ref } from 'vue'
import {
  ElAlert, ElButton, ElCard, ElDescriptions, ElDescriptionsItem, ElForm, ElFormItem,
  ElInputNumber, ElOption, ElSelect, ElTag,
} from 'element-plus'
import { Refresh, Setting } from '@element-plus/icons-vue'
import { modelStatus, preferences, refreshModel } from '../session'

const form = reactive({ ...preferences })
const error = ref('')
const saved = ref(false)

function save() {
  if (!Number.isInteger(form.quizCount) || form.quizCount < 1 || form.quizCount > 8) return
  Object.assign(preferences, form)
  saved.value = true
}

async function refresh() {
  error.value = ''
  try {
    await refreshModel()
  } catch (exception) {
    error.value = exception.message
  }
}
</script>

<template>
  <section class="page">
    <div class="page-heading"><h1><Setting class="heading-icon" />设置</h1></div>
    <ElCard v-if="modelStatus" shadow="never">
      <template #header><div class="row"><h2>模型服务</h2><ElButton text :icon="Refresh" @click="refresh">刷新状态</ElButton></div></template>
      <ElDescriptions :column="1" border>
        <ElDescriptionsItem label="聊天模型">{{ modelStatus.model }}</ElDescriptionsItem>
        <ElDescriptionsItem label="模型接口">{{ modelStatus.profile === 'deepseek' ? 'DeepSeek（OpenAI 兼容）' : 'OpenAI 兼容' }}</ElDescriptionsItem>
        <ElDescriptionsItem label="向量服务">{{ modelStatus.embedding }}</ElDescriptionsItem>
        <ElDescriptionsItem label="服务端密钥"><ElTag :type="modelStatus.configured ? 'success' : 'warning'" effect="plain">{{ modelStatus.configured ? '已配置' : '待配置' }}</ElTag></ElDescriptionsItem>
      </ElDescriptions>
    </ElCard>
    <ElAlert v-if="error" :title="error" type="error" show-icon />
    <ElCard shadow="never">
      <template #header><h2>使用偏好</h2></template>
      <ElForm label-position="top" class="settings-form" @submit.prevent="save" @change="saved = false">
        <ElFormItem label="默认资料范围"><ElSelect v-model="form.scope"><ElOption value="personal" label="个人知识" /><ElOption value="public" label="公共知识" /></ElSelect></ElFormItem>
        <ElFormItem label="默认检索方式"><ElSelect v-model="form.searchMode"><ElOption value="semantic" label="语义检索" /><ElOption value="keyword" label="关键词" /></ElSelect></ElFormItem>
        <ElFormItem label="默认题量"><ElInputNumber v-model="form.quizCount" :min="1" :max="8" /></ElFormItem>
        <ElButton type="primary" native-type="submit">保存设置</ElButton>
        <span v-if="saved" class="saved-label" role="status">已保存</span>
      </ElForm>
    </ElCard>
  </section>
</template>
