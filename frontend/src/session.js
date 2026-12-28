import { reactive, ref, watch } from 'vue'
import { api, setToken } from './api'

export const user = ref(null)
export const modelStatus = ref(null)

export function clearSession() {
  setToken(null)
  user.value = null
  modelStatus.value = null
}

let saved
try {
  saved = JSON.parse(localStorage.getItem('knowledge-library-preferences') || '{}')
} catch {
  saved = {}
}

export const preferences = reactive({
  scope: saved?.scope === 'public' ? 'public' : 'personal',
  searchMode: saved?.searchMode === 'keyword' ? 'keyword' : 'semantic',
  quizCount: Number.isInteger(saved?.quizCount) && saved.quizCount >= 1 && saved.quizCount <= 8
    ? saved.quizCount : 3,
})

watch(preferences, () => {
  localStorage.setItem('knowledge-library-preferences', JSON.stringify(preferences))
})

export async function refreshModel() {
  modelStatus.value = await api('/api/ai/status')
}
