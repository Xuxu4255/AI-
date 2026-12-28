<script setup>
import { nextTick, ref, watch } from 'vue'
import { ElButton, ElIcon, ElInput, ElRadioButton, ElRadioGroup } from 'element-plus'
import { Close, MagicStick, Promotion } from '@element-plus/icons-vue'
import WritingContent from '../WritingContent.vue'
import { modelStatus } from '../../session'

const props = defineProps({ agent: Object, selected: Number })
defineEmits(['close'])
const prompt = ref('')
const viewport = ref(null)
const examples = ['润色选中的文字', '从光标处续写', '解释这段代码', '检查错别字和逻辑']
function submit() {
  if (!prompt.value.trim() || props.agent.busy) return
  props.agent.send(prompt.value)
  prompt.value = ''
}
function keydown(event) {
  if (event.key === 'Enter' && !event.isComposing && !event.shiftKey) {
    event.preventDefault()
    submit()
  }
}
watch(
  () => props.agent.messages,
  async () => {
    const el = viewport.value
    if (!el || el.scrollHeight - el.scrollTop - el.clientHeight > 90) return
    await nextTick()
    el.scrollTop = el.scrollHeight
  },
  { deep: true },
)
</script>

<template>
  <aside class="assistant-panel" aria-label="AI 写作助手">
    <div class="row">
      <h2>
        <ElIcon><MagicStick /></ElIcon> AI 写作助手
      </h2>
      <ElButton text circle :icon="Close" aria-label="折叠写作助手" @click="$emit('close')" />
    </div>
    <ElRadioGroup v-model="agent.mode" :disabled="agent.busy" aria-label="助手模式">
      <ElRadioButton value="auto">自动</ElRadioButton>
      <ElRadioButton value="chat">对话</ElRadioButton>
      <ElRadioButton value="edit">编辑</ElRadioButton>
    </ElRadioGroup>
    <div ref="viewport" class="thread">
      <div v-if="!agent.messages.length" class="starter">
        <p>
          {{
            agent.mode === 'auto'
              ? '根据要求回答问题或提出修改建议。'
              : agent.mode === 'chat'
                ? '只在这里回答，写作时可以继续编辑。'
                : '修改会标在正文中，接受后才会生效。'
          }}
        </p>
        <ElButton v-for="text in examples" :key="text" plain @click="prompt = text">{{
          text
        }}</ElButton>
      </div>
      <template v-for="(entry, i) in agent.messages" :key="i">
        <div v-if="entry.role === 'user'" class="question">{{ entry.text }}</div>
        <article v-else>
          <details v-if="entry.tools.length">
            <summary>工具调用 · {{ entry.tools.length }}</summary>
            <div v-for="tool in entry.tools" :key="tool.id" class="tool">
              <strong>{{ tool.tool }}</strong>
              <span>{{ tool.args }} · {{ tool.result || '执行中' }}</span>
              <small v-if="tool.elapsed != null">{{ tool.elapsed }} ms</small>
            </div>
          </details>
          <WritingContent v-if="entry.text" :content="entry.text" />
          <p v-if="entry.status" class="muted" role="status">{{ entry.status }}</p>
          <p v-if="entry.error" class="error" role="alert">{{ entry.error }}</p>
          <div v-if="!agent.busy" class="actions">
            <template v-if="entry.text && !entry.isEdit">
              <ElButton link type="primary" @click="agent.insertAnswer(entry.text, false)"
                >插入光标处</ElButton
              >
              <ElButton link type="primary" @click="agent.insertAnswer(entry.text, true)"
                >追加至文末</ElButton
              >
            </template>
            <ElButton
              v-if="i === agent.messages.length - 1"
              link
              @click="agent.send(entry.prompt, true)"
              >重新生成</ElButton
            >
          </div>
        </article>
      </template>
    </div>
    <div class="row muted context">
      <span>{{ modelStatus?.model || '写作助手' }}</span>
      <span>{{ selected ? '选中 ' + selected + ' 字' : '当前文档' }}</span>
    </div>
    <ElInput
      v-model="prompt"
      type="textarea"
      :rows="3"
      maxlength="3000"
      resize="vertical"
      aria-label="写作要求"
      placeholder="输入要求，Shift + Enter 换行"
      @keydown="keydown"
    />
    <div class="row">
      <ElButton
        text
        :disabled="agent.busy || !agent.messages.length"
        @click="agent.messages.length = 0"
        >清空对话</ElButton
      >
      <ElButton v-if="agent.running" type="danger" plain @click="agent.stop">停止生成</ElButton>
      <ElButton
        v-else
        type="primary"
        :icon="Promotion"
        :disabled="agent.busy || !prompt.trim()"
        @click="submit"
        >发送</ElButton
      >
    </div>
  </aside>
</template>

<style scoped>
.assistant-panel {
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-width: 0;
  height: max(590px, 76dvh);
  padding: 14px 16px;
  background: white;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 5px;
  position: sticky;
  top: 10px;
}
.assistant-panel :deep(.el-radio-group) {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
}
.assistant-panel :deep(.el-radio-button__inner) {
  width: 100%;
}
h2 {
  display: flex;
  align-items: center;
  gap: 7px;
}
h2 .el-icon {
  color: var(--el-color-primary);
}
.thread {
  flex: 1;
  overflow: auto;
  min-height: 0;
  overflow-wrap: anywhere;
  scrollbar-gutter: stable;
}
.starter {
  display: grid;
  gap: 10px;
  color: #606266;
  padding: 8px 0;
}
.starter .el-button {
  justify-content: flex-start;
  margin: 0;
}
.question {
  padding: 10px 12px;
  background: #ecf5ff;
  border-radius: 8px;
  white-space: pre-wrap;
}
article {
  margin: 12px 0 18px;
}
details {
  background: #f6f8fa;
  border-radius: 5px;
  margin-bottom: 10px;
  padding: 6px 10px;
  color: #546379;
  font-size: 13px;
}
summary {
  cursor: pointer;
}
.tool {
  display: grid;
  border-top: 1px solid #dde4ef;
  margin-top: 5px;
  padding: 5px 0;
}
.actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 6px;
}
.actions .el-button {
  margin: 0;
  font-size: 13px;
}
.context {
  font-size: 12px;
  overflow-wrap: anywhere;
}
.error {
  color: var(--el-color-danger);
}
</style>
