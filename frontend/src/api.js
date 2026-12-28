const tokenKey = 'knowledge-library-token'

export function getToken() {
  return sessionStorage.getItem(tokenKey)
}

export function setToken(token) {
  if (token) sessionStorage.setItem(tokenKey, token)
  else sessionStorage.removeItem(tokenKey)
}

async function request(path, { body, method = body ? 'POST' : 'GET', signal } = {}) {
  const token = getToken()
  const headers = { ...(body && { 'Content-Type': 'application/json' }) }
  if (token) headers.Authorization = 'Bearer ' + token
  const response = await fetch(path, { method, headers, body: body && JSON.stringify(body), signal })
  if (!response.ok) {
    if (response.status === 401 && token) window.dispatchEvent(new Event('session-expired'))
    const payload = await response.json().catch(() => ({}))
    const message = typeof payload.detail === 'string'
      ? payload.detail
      : Array.isArray(payload.detail)
        ? payload.detail.map((item) => item.msg).join('，')
        : '请求失败，请稍后重试'
    throw Object.assign(new Error(message), { status: response.status })
  }
  return response
}

export async function api(path, options) {
  return (await request(path, options)).json()
}

export function streamChat(body, signal, onEvent) {
  return streamEvents('/api/ai/chat/stream', body, signal, onEvent, ['done'])
}

export function streamWriting(body, signal, onEvent) {
  return streamEvents('/api/writing/stream', body, signal, onEvent, ['task_done', 'task_stopped', 'task_error'])
}

async function streamEvents(path, body, signal, onEvent, terminal) {
  const response = await request(path, { body, signal })
  if (!response.headers.get('content-type')?.includes('text/event-stream') || !response.body) {
    throw new Error('未收到有效的回答流')
  }
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
  let pending = ''
  let type = 'message'
  let lines = []
  let completed = false

  function readLine(line) {
    if (line === '') {
      if (lines.length) {
        const payload = JSON.parse(lines.join('\n'))
        onEvent(type, payload)
        completed = completed || terminal.includes(type)
      }
      type = 'message'
      lines = []
    } else if (line.startsWith('event:')) {
      type = line.slice(6).trim()
    } else if (line.startsWith('data:')) {
      lines.push(line.slice(5).replace(/^ /, ''))
    }
  }

  try {
    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      pending += value
      let newline = pending.indexOf('\n')
      while (newline !== -1) {
        readLine(pending.slice(0, newline).replace(/\r$/, ''))
        pending = pending.slice(newline + 1)
        newline = pending.indexOf('\n')
      }
    }
    if (!completed) throw new Error('回答流已中断，请重试')
  } finally {
    await reader.cancel().catch(() => {})
    reader.releaseLock()
  }
}
