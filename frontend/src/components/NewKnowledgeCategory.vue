<script setup>
import { reactive, ref } from 'vue'
import { ElAlert, ElButton, ElDialog, ElForm, ElFormItem, ElInput, ElMessage } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import { api } from '../api'

defineProps({ disabled: Boolean })
const emit = defineEmits(['created'])
const categoryDialog = ref(false)
const categorySaving = ref(false)
const categoryError = ref('')
const categoryForm = reactive({ name: '', description: '' })

function newCategory() {
  Object.assign(categoryForm, { name: '', description: '' })
  categoryError.value = ''
  categoryDialog.value = true
}

async function saveCategory() {
  if (categorySaving.value || !categoryForm.name.trim()) return
  categorySaving.value = true
  categoryError.value = ''
  try {
    const result = await api('/api/categories', {
      body: { name: categoryForm.name.trim(), description: categoryForm.description.trim() || null },
    })
    emit('created', result.category)
    categoryDialog.value = false
    ElMessage.success('知识门类已创建')
  } catch (exception) {
    categoryError.value = exception.message
  } finally {
    categorySaving.value = false
  }
}
</script>

<template>
  <ElButton link type="primary" :icon="Plus" :disabled="disabled" @click="newCategory">新建知识门类</ElButton>
  <ElDialog v-model="categoryDialog" append-to-body title="新建知识门类" width="min(480px, 92vw)"
    :show-close="!categorySaving" :close-on-click-modal="false" :close-on-press-escape="!categorySaving">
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
</template>
