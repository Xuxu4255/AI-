import { onBeforeUnmount, onMounted, ref } from 'vue'

export function useWritingSurface(dialogOpen) {
  const surface = ref(null)
  const panes = ref(null)
  const expanded = ref(false)
  const placeholderHeight = ref('')
  const paneHeight = ref('')
  const atEdge = ref(false)
  let drag = null

  async function enterFullscreen() {
    placeholderHeight.value = surface.value.offsetHeight + 'px'
    expanded.value = true
    surface.value.focus({ preventScroll: true })
    try {
      await surface.value.requestFullscreen?.()
    } catch {
      // Keep the viewport layout when the browser denies native fullscreen.
    }
  }

  function leaveFullscreen() {
    expanded.value = false
    placeholderHeight.value = ''
    if (document.fullscreenElement === surface.value) {
      document.exitFullscreen().catch(() => {})
    }
  }

  function syncFullscreen() {
    if (expanded.value && document.fullscreenElement !== surface.value) leaveFullscreen()
  }

  function onEscape(event) {
    if (
      expanded.value &&
      event.key === 'Escape' &&
      !event.defaultPrevented &&
      !dialogOpen() &&
      !document.fullscreenElement
    ) {
      leaveFullscreen()
    }
  }

  function setHeight(height) {
    paneHeight.value = Math.round(Math.max(220, Math.min(window.innerHeight, height))) + 'px'
  }

  function startResize(event) {
    if (event.button !== 0 || drag) return
    const height = panes.value.firstElementChild.offsetHeight
    drag = {
      id: event.pointerId,
      startY: event.clientY,
      height,
      original: paneHeight.value,
      rows: panes.value.offsetHeight > height + 1 ? 2 : 1,
    }
    event.currentTarget.setPointerCapture(event.pointerId)
  }

  function moveResize(event) {
    if (!drag || event.pointerId !== drag.id) return
    const delta = event.clientY - drag.startY
    atEdge.value = delta >= 12 && event.clientY >= window.innerHeight - 12
    setHeight(drag.height + delta / drag.rows)
  }

  function endResize(event) {
    if (!drag || event.pointerId !== drag.id) return
    if (event.type === 'pointerup' && event.clientY !== drag.startY) moveResize(event)
    const maximize = event.type === 'pointerup' && atEdge.value
    if (maximize || event.type !== 'pointerup') paneHeight.value = drag.original
    drag = null
    atEdge.value = false
    if (maximize) enterFullscreen()
  }

  function stepHeight(delta) {
    setHeight(panes.value.firstElementChild.offsetHeight + delta)
  }

  onMounted(() => {
    document.addEventListener('fullscreenchange', syncFullscreen)
    document.addEventListener('keydown', onEscape)
  })
  onBeforeUnmount(() => {
    document.removeEventListener('fullscreenchange', syncFullscreen)
    document.removeEventListener('keydown', onEscape)
    if (expanded.value) leaveFullscreen()
  })

  return {
    surface,
    panes,
    expanded,
    placeholderHeight,
    paneHeight,
    atEdge,
    enterFullscreen,
    leaveFullscreen,
    startResize,
    moveResize,
    endResize,
    stepHeight,
  }
}
