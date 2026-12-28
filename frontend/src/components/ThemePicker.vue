<script setup>
import { ElIcon, ElRadioButton, ElRadioGroup } from 'element-plus'
import { Moon, Sunny } from '@element-plus/icons-vue'
import { selectTheme, theme } from '../theme'
</script>

<template>
  <ElRadioGroup
    :model-value="theme"
    class="theme-picker"
    aria-label="全局主题"
    @update:model-value="selectTheme"
  >
    <ElRadioButton value="light" title="浅色模式">
      <ElIcon><Sunny /></ElIcon><span>浅色</span>
    </ElRadioButton>
    <ElRadioButton value="dark" title="深色模式">
      <ElIcon><Moon /></ElIcon><span>深色</span>
    </ElRadioButton>
  </ElRadioGroup>
</template>

<style scoped>
.theme-picker {
  flex-wrap: nowrap;
  padding: 3px;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 10px;
  background: var(--el-fill-color-light);
}
.theme-picker :deep(.el-radio-button .el-radio-button__inner) {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  border: none;
  box-shadow: none;
  border-radius: 7px;
  background: transparent;
  padding: 8px 11px;
  font-weight: 500;
}
.theme-picker :deep(.el-radio-button.is-active .el-radio-button__inner) {
  color: var(--app-accent);
  background: var(--el-bg-color);
  box-shadow: 0 1px 4px rgb(0 0 0 / 12%);
}
.theme-picker :deep(input:focus-visible + span) {
  outline: 2px solid var(--el-color-primary);
}
@media (max-width: 720px) {
  .theme-picker :deep(.el-radio-button .el-radio-button__inner) {
    width: 38px;
    height: 36px;
    font-size: 17px;
  }
  .theme-picker .el-icon + span {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
  }
}
</style>
