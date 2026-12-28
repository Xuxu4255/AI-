<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import {
  ElAlert, ElButton, ElCard, ElEmpty, ElForm, ElFormItem, ElInput, ElInputNumber,
  ElOption, ElRadio, ElRadioGroup, ElSelect, ElTag,
} from 'element-plus'
import { Plus, Promotion } from '@element-plus/icons-vue'
import { api, streamChat } from '../api'
import Sources from '../components/Sources.vue'
import { modelStatus, preferences } from '../session'

const props = defineProps({ mode: { type: String, required: true } })
const route = useRoute()
const isQuiz = computed(() => props.mode === 'quiz')
const focusId = computed(() => {
  const value = Number(route.query.knowledge)
  return Number.isSafeInteger(value) && value > 0 ? value : null
})
const scope = ref(['personal', 'public'].includes(route.query.scope) ? route.query.scope : preferences.scope)
const count = ref(preferences.quizCount)
const title = computed(() => isQuiz.value ? 'AI 出题' : 'AI 问答')
const prompt = ref('')
const messages = ref([])
const history = ref([])
const conversation = ref(null)
const tools = ref([])
const status = ref('')
const error = ref('')
const busy = ref(false)
const quiz = ref(null)
const answers = ref([])
const assessment = ref(null)
const grading = ref(false)
const messageViewport = ref(null)
const followingLatest = ref(true)
let controller
const toolLabels = {
  search_materials: '检索资料',
  get_knowledge: '读取知识',
  generate_quiz: '生成测验',
}

async function loadHistory() {
  if (isQuiz.value) return
  try {
    history.value = (await api('/api/ai/conversations')).items
  } catch (exception) {
    error.value = exception.message
  }
}

function newConversation() {
  conversation.value = null
  followingLatest.value = true
  messages.value = []
  tools.value = []
  status.value = ''
  error.value = ''
  quiz.value = null
  assessment.value = null
}

function trackMessageScroll() {
  const viewport = messageViewport.value
  if (viewport) {
    followingLatest.value = viewport.scrollHeight - viewport.clientHeight - viewport.scrollTop <= 48
  }
}

function showLatest() {
  followingLatest.value = true
  const viewport = messageViewport.value
  if (viewport) viewport.scrollTop = viewport.scrollHeight
}

watch(
  () => [messages.value.length, messages.value.at(-1)?.text, messages.value.at(-1)?.sources, status.value],
  () => {
    if (followingLatest.value) showLatest()
  },
  { flush: 'post' },
)

async function openConversation(id) {
  if (busy.value || id === conversation.value) return
  error.value = ''
  try {
    const result = await api('/api/ai/conversations/' + id)
    newConversation()
    conversation.value = id
    messages.value = result.messages
  } catch (exception) {
    error.value = exception.message
  }
}

function setQuiz(data) {
  quiz.value = data
  answers.value = data.questions.map(() => null)
  assessment.value = null
}

async function openQuiz(id) {
  try {
    setQuiz(await api('/api/ai/quizzes/' + id))
  } catch (exception) {
    error.value = exception.message
  }
}

async function grade() {
  if (grading.value || !quiz.value) return
  error.value = ''
  grading.value = true
  try {
    assessment.value = await api('/api/ai/quizzes/' + quiz.value.id + '/submit', {
      body: { answers: answers.value },
    })
  } catch (exception) {
    error.value = exception.message
  } finally {
    grading.value = false
  }
}

async function submit() {
  const text = prompt.value.trim()
  if (busy.value || !text) return
  error.value = ''
  status.value = ''
  tools.value = []
  if (isQuiz.value) {
    quiz.value = null
    assessment.value = null
  }
  busy.value = true
  followingLatest.value = true
  const current = new AbortController()
  controller = current
  const previous = messages.value.length
  messages.value.push({ role: 'user', text }, { role: 'assistant', text: '', sources: [], quiz_id: null })
  const answer = messages.value.at(-1)
  try {
    await streamChat({
      message: text,
      conversation_id: conversation.value,
      scope: { space: scope.value, knowledge_id: focusId.value },
      mode: props.mode,
      quiz_count: count.value || preferences.quizCount,
    }, current.signal, (event, data) => {
      if (event === 'status') status.value = data.message
      if (event === 'tool_start') tools.value.push({ ...data, status: 'active' })
      if (event === 'tool_end') {
        const tool = tools.value.find((item) => item.id === data.id)
        if (tool) Object.assign(tool, data)
      }
      if (event === 'delta') answer.text += data.text
      if (event === 'sources') answer.sources = data.items
      if (event === 'quiz') {
        answer.quiz_id = data.id
        setQuiz(data)
      }
      if (event === 'error') throw new Error(data.message)
      if (event === 'done') conversation.value = data.conversation_id
    })
    prompt.value = ''
    await loadHistory()
  } catch (exception) {
    messages.value.splice(previous)
    if (exception.name !== 'AbortError') error.value = exception.message
  } finally {
    status.value = ''
    busy.value = false
    if (controller === current) controller = null
  }
}

onMounted(loadHistory)
onUnmounted(() => controller?.abort())
</script>

<template>
  <section class="page" :class="{ 'qa-page': !isQuiz }">
    <div class="page-heading"><h1>{{ title }}</h1></div>
    <ElAlert v-if="modelStatus && !modelStatus.configured" title="服务端模型密钥尚未配置" type="warning" :closable="false" show-icon />
    <div class="assistant-grid" :class="isQuiz ? 'quiz-grid' : 'qa-grid'">
      <ElCard shadow="never" class="dialog-card">
        <div v-if="focusId" class="selected-source">当前资料：{{ route.query.title || ('资料 ' + focusId) }}</div>
        <div ref="messageViewport" class="message-viewport" :tabindex="isQuiz ? undefined : 0"
          :role="isQuiz ? undefined : 'region'" :aria-label="isQuiz ? undefined : '对话内容'"
          @scroll.passive="trackMessageScroll">
          <ElEmpty v-if="!messages.length && !isQuiz" :image-size="70" description="输入问题开始对话" />
          <div v-if="messages.length" class="messages">
            <article v-for="(message, index) in messages" :key="index" class="message" :class="message.role">
              <strong>{{ message.role === 'user' ? '你' : title }}</strong>
              <p v-if="message.text">{{ message.text }}</p>
              <Sources :items="message.sources" />
              <ElButton v-if="message.quiz_id && quiz?.id !== message.quiz_id" text type="primary" @click="openQuiz(message.quiz_id)">打开测验</ElButton>
            </article>
          </div>
        </div>
        <div v-if="status || tools.length" class="toolbar" role="status">
          <span v-if="status" class="muted">{{ status }}</span>
          <ElTag v-for="tool in tools" :key="tool.id" :type="tool.status === 'error' ? 'danger' : 'info'" effect="plain">
            {{ toolLabels[tool.tool] || tool.tool }} · {{ { active: '进行中', success: '完成', error: '失败' }[tool.status] || tool.status }}
          </ElTag>
        </div>
        <ElForm class="assistant-composer" label-position="top" @submit.prevent="submit">
          <ElFormItem :label="isQuiz ? '测验主题' : '你的问题'">
            <ElInput v-model="prompt" type="textarea" :rows="isQuiz ? 3 : 4" :maxlength="isQuiz ? 500 : 2000" :disabled="busy" />
          </ElFormItem>
          <div class="toolbar">
            <ElFormItem label="资料范围">
              <ElSelect v-model="scope" :disabled="busy || Boolean(focusId)">
                <ElOption value="personal" label="个人知识" /><ElOption value="public" label="公共知识" />
              </ElSelect>
            </ElFormItem>
            <ElFormItem v-if="isQuiz" label="题量">
              <ElInputNumber v-model="count" :min="1" :max="8" :disabled="busy" />
            </ElFormItem>
            <div class="composer-actions push">
              <ElButton v-if="!isQuiz && !followingLatest" text type="primary" @click="showLatest">回到最新</ElButton>
              <ElButton v-if="busy" @click="controller?.abort()">停止</ElButton>
              <ElButton v-else native-type="submit" type="primary" :icon="Promotion"
                :disabled="!prompt.trim() || modelStatus?.configured === false">{{ isQuiz ? '生成测验' : '发送' }}</ElButton>
            </div>
          </div>
        </ElForm>
        <ElAlert v-if="error" :title="error" type="error" :closable="false" show-icon />
      </ElCard>
      <ElCard v-if="!isQuiz" shadow="never" class="history-card">
        <div class="row"><h2>对话记录</h2><ElButton :icon="Plus" text type="primary" :disabled="busy" @click="newConversation">新建</ElButton></div>
        <div class="history-list" role="region" aria-label="对话记录" tabindex="0">
          <ElEmpty v-if="!history.length" :image-size="44" description="暂无对话" />
          <button v-for="item in history" :key="item.id" class="history-item" type="button"
            :aria-current="item.id === conversation ? 'true' : undefined"
            :disabled="busy" @click="openConversation(item.id)">{{ item.title }}</button>
        </div>
      </ElCard>
    </div>
    <ElCard v-if="quiz" shadow="never" class="assessment-card">
      <div class="row"><h2>{{ quiz.title }}</h2><ElButton text @click="quiz = null">收起</ElButton></div>
      <form @submit.prevent="grade">
        <fieldset v-for="(question, index) in quiz.questions" :key="index">
          <legend>{{ index + 1 }}. {{ question.prompt }}</legend>
          <ElRadioGroup v-model="answers[index]" :disabled="Boolean(assessment)" class="quiz-options">
            <ElRadio v-for="(option, optionIndex) in question.options" :key="optionIndex" :value="optionIndex">{{ option }}</ElRadio>
          </ElRadioGroup>
          <div v-if="assessment" class="review">
            <strong>{{ assessment.results[index].correct ? '回答正确' : '正确答案：' + question.options[assessment.results[index].answer_index] }}</strong>
            <p>{{ assessment.results[index].explanation }}</p>
            <Sources :items="[assessment.results[index].source]" />
          </div>
        </fieldset>
        <p v-if="assessment" role="status">得分 {{ assessment.score }} / {{ assessment.total }}</p>
        <ElButton v-else type="primary" native-type="submit" :loading="grading">提交测验</ElButton>
      </form>
    </ElCard>
  </section>
</template>
