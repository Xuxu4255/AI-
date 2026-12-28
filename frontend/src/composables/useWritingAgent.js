import { computed, nextTick, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { api, streamWriting } from '../api'
import { checkSuggestion, reviewChanges } from '../writingReview'

function warn(message) {
  ElMessage.warning({ message, appendTo: document.fullscreenElement || document.body })
}

export function useWritingAgent(draft, editor, view, saving) {
  const selection = ref({ start: 0, end: 0 })
  const mode = ref('auto')
  const running = ref(false)
  const editing = ref(false)
  const messages = ref([])
  const items = ref([])
  const active = ref(0)
  const editingIndex = ref(null)
  const suggestionText = ref('')
  const lastRound = ref(null)
  const locked = computed(() => saving.value || editing.value || items.value.length > 0)
  const busy = computed(() => saving.value || running.value || items.value.length > 0)
  let taskId, controller, baseline
  let version = 0
  watch(
    () => draft.content,
    () => {
      version++
    },
    { flush: 'sync' },
  )

  function jump(index) {
    if (!items.value.length) return
    active.value = (index + items.value.length) % items.value.length
    nextTick(() => {
      const item = items.value[active.value]
      if (item) editor.value?.jump(item.end)
    })
  }

  function review(action, index = null) {
    if (running.value || !items.value.length) return
    if (action === 'edit') {
      editingIndex.value = index
      suggestionText.value = items.value[index].text
      return
    }
    if (action === 'accept' && baseline.current !== draft.content) {
      warn('原文已变化，请拒绝后重新生成。')
      return
    }
    const { changes, pending } = reviewChanges(
      draft.content,
      items.value,
      index,
      action === 'accept',
    )
    items.value = pending
    if (changes.length) {
      editor.value.apply(changes)
      baseline.current = draft.content
      lastRound.value = { ...baseline }
    }
    jump(Math.min(index ?? 0, pending.length - 1))
  }

  function acceptEdited() {
    const index = editingIndex.value
    if (index === null) return
    items.value[index].text = suggestionText.value.replace(/\r\n?/g, '\n')
    editingIndex.value = null
    review('accept', index)
  }

  function undoRound() {
    if (busy.value || !lastRound.value) return
    if (draft.content !== lastRound.value.current) {
      warn('正文有后续改动，请先用 Ctrl + Z 撤销这些改动。')
      return
    }
    editor.value.replace(lastRound.value.before)
    lastRound.value = null
  }

  function insertAnswer(text, append) {
    if (busy.value) return
    const at = append ? draft.content.length : selection.value.end
    const before = draft.content
    const insert = (append && before ? '\n\n' : '') + text
    if (view.value === 'preview') view.value = 'edit'
    editor.value.apply({ from: at, insert }, at + insert.length)
    lastRound.value = { before, current: draft.content }
  }

  function stop() {
    if (!controller || controller.signal.aborted) return
    controller.abort()
    if (taskId) api('/api/writing/' + taskId + '/stop', { method: 'POST' }).catch(() => {})
  }

  async function send(prompt, retry = false) {
    const message = prompt.trim()
    if (!message || busy.value) return
    if (Array.from(draft.content).length > 50000) {
      warn('写作助手单次支持最多 50000 字，请缩短文稿。')
      return
    }
    if (retry) messages.value.splice(-2)
    const history = messages.value
      .filter((m) => m.text)
      .slice(-12)
      .map((m) => ({ role: m.role, text: Array.from(m.text).slice(-6000).join('') }))
    const document = {
      title: draft.title,
      category: draft.category?.name || '',
      content: draft.content,
      ...selection.value,
      version,
    }
    const request = { document, message, mode: mode.value, history }
    const answer = reactive({
      role: 'assistant',
      text: '',
      tools: [],
      status: '正在分析要求',
      prompt: message,
    })
    messages.value.push({ role: 'user', text: message }, answer)
    running.value = true
    editing.value = mode.value !== 'chat'
    baseline = { before: draft.content, current: draft.content }
    controller = new AbortController()
    taskId = null
    let stopped = false
    const receive = (event, data) => {
      if (controller.signal.aborted) return
      if (event === 'task_start') taskId = data.id
      if (event === 'mode') {
        editing.value = data.mode === 'edit'
        answer.status = editing.value ? '正在定位修改位置' : '正在回答'
      }
      if (event === 'tool_start') answer.tools.push(data)
      if (event === 'tool_end')
        Object.assign(
          answer.tools.find((t) => t.id === data.id),
          data,
        )
      if (event === 'message_delta') answer.text += data.text
      if (event === 'edit_start') {
        if (request.mode === 'chat' || version !== data.version)
          throw new Error('无法应用过期的建议。')
        checkSuggestion(draft.content, items.value, data)
        if (view.value === 'preview') view.value = 'edit'
        items.value.push({ ...data, text: '', partial: true })
        answer.status = '正在生成第 ' + items.value.length + ' 处修改'
        jump(items.value.length - 1)
      }
      if (event === 'edit_delta' || event === 'edit_end') {
        const item = items.value.find((item) => item.id === data.id)
        if (!item) throw new Error('建议流已中断。')
        if (event === 'edit_delta') item.text += data.text
        else item.partial = false
      }
      if (event === 'task_error') throw new Error(data.message)
      if (event === 'task_stopped') stopped = true
    }

    try {
      await streamWriting(request, controller.signal, receive)
    } catch (error) {
      stopped = controller.signal.aborted
      if (!stopped) {
        answer.error = error.message
        items.value = []
      }
    } finally {
      for (const tool of answer.tools) {
        if (!tool.result) Object.assign(tool, { ok: false, result: stopped ? '已停止' : '中断' })
      }
      items.value = items.value.filter(
        (item) => item.text || (!item.partial && item.operation === 'delete'),
      )
      for (const item of items.value) item.text = item.text.replace(/\r\n?/g, '\n')
      if (items.value.length) {
        answer.text = '已生成 ' + items.value.length + ' 处修改建议，请在正文中确认。'
        answer.isEdit = true
        jump(0)
      }
      answer.status = stopped ? '已停止生成' : ''
      running.value = false
      editing.value = false
      controller = taskId = null
    }
  }

  onBeforeUnmount(stop)
  return reactive({
    selection,
    mode,
    running,
    locked,
    busy,
    messages,
    items,
    active,
    lastRound,
    editingIndex,
    suggestionText,
    acceptEdited,
    review,
    send,
    stop,
    insertAnswer,
    undoRound,
    jump,
  })
}
