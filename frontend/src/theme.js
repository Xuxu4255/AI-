import { ref, watch } from 'vue'

const themeKey = 'knowledge-library-theme'

function readTheme() {
  try {
    const saved = localStorage.getItem(themeKey) ?? localStorage.getItem('knowledge-library-writing-theme')
    return saved === 'light' ? 'light' : 'dark'
  } catch {
    return 'dark'
  }
}

export const theme = ref(readTheme())

watch(theme, (value) => {
  document.documentElement.classList.toggle('dark', value === 'dark')
}, { immediate: true, flush: 'sync' })

export function selectTheme(value) {
  theme.value = value
  try {
    localStorage.setItem(themeKey, value)
  } catch {
    // Keep the choice for this session if browser storage is unavailable.
  }
}

window.addEventListener('storage', (event) => {
  if (event.key === themeKey) theme.value = readTheme()
})
