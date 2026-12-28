<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Compartment, EditorState, StateEffect, StateField } from '@codemirror/state'
import {
  Decoration,
  EditorView,
  WidgetType,
  keymap,
  lineNumbers,
  placeholder,
} from '@codemirror/view'
import {
  defaultKeymap,
  history,
  historyKeymap,
  indentWithTab,
  isolateHistory,
} from '@codemirror/commands'
import {
  bracketMatching,
  defaultHighlightStyle,
  indentOnInput,
  syntaxHighlighting,
} from '@codemirror/language'
import { insertFence } from '../../writingBlocks'

const props = defineProps({
  modelValue: String,
  locked: Boolean,
  generating: Boolean,
  suggestions: Array,
  active: Number,
})
const emit = defineEmits(['update:modelValue', 'selection', 'review'])
const host = ref(null)
const lock = new Compartment()
const setDiff = StateEffect.define()
let view

class InsertionPoint extends WidgetType {
  toDOM() {
    const mark = document.createElement('span')
    mark.textContent = '＋'
    mark.className = 'insert-point'
    mark.title = '将在此处插入'
    return mark
  }
}

class Suggestion extends WidgetType {
  constructor(item, index, busy, active) {
    super()
    this.item = item
    this.index = index
    this.busy = busy
    this.active = active
  }

  toDOM() {
    const el = document.createElement('div')
    el.className = 'inline-change' + (this.active ? ' current' : '')
    const label = el.appendChild(document.createElement('div'))
    label.className = 'change-label'
    const item = this.item
    label.textContent =
      '建议 ' +
      (this.index + 1) +
      (item.partial ? ' · 未完成' : '') +
      (item.instruction ? ' · ' + item.instruction : '')
    const text = el.appendChild(document.createElement('div'))
    text.className = 'addition'
    text.textContent = item.text || (item.operation === 'delete' ? '删除标红的原文' : '正在生成…')
    if (!this.busy) {
      for (const [action, title] of [
        ['edit', '编辑建议'],
        ['reject', '拒绝'],
        ['accept', '接受'],
      ]) {
        const button = el.appendChild(document.createElement('button'))
        button.type = 'button'
        button.textContent = title
        button.onclick = () => emit('review', action, this.index)
      }
    }
    return el
  }
}

// Review overlays never become part of the document or its undo history.
const differences = StateField.define({
  create: () => Decoration.none,
  update(value, transaction) {
    for (const effect of transaction.effects) if (effect.is(setDiff)) return effect.value
    return transaction.docChanged ? Decoration.none : value
  },
  provide: (field) => EditorView.decorations.from(field),
})

function draw() {
  if (!view) return
  const ranges = []
  props.suggestions.forEach((item, index) => {
    if (item.end > view.state.doc.length) return
    if (item.start < item.end) {
      ranges.push(Decoration.mark({ class: 'removed-text' }).range(item.start, item.end))
    } else {
      ranges.push(Decoration.widget({ widget: new InsertionPoint(), side: -1 }).range(item.start))
    }
    const widget = new Suggestion(item, index, props.generating, index === props.active)
    ranges.push(
      Decoration.widget({ widget, block: true, side: 1 + index }).range(
        view.state.doc.lineAt(item.end).to,
      ),
    )
  })
  view.dispatch({ effects: setDiff.of(Decoration.set(ranges, true)) })
}

function access(locked) {
  return [EditorState.readOnly.of(locked), EditorView.editable.of(!locked)]
}

onMounted(() => {
  view = new EditorView({
    parent: host.value,
    doc: props.modelValue,
    extensions: [
      lineNumbers(),
      EditorView.lineWrapping,
      history(),
      differences,
      lock.of(access(props.locked)),
      EditorView.contentAttributes.of({
        'aria-label': '正文',
        role: 'textbox',
        'aria-multiline': 'true',
      }),
      placeholder('开始写作，或通过「插入代码块」添加代码…'),
      syntaxHighlighting(defaultHighlightStyle),
      indentOnInput(),
      bracketMatching(),
      keymap.of([...defaultKeymap, ...historyKeymap, indentWithTab]),
      EditorView.updateListener.of((update) => {
        if (update.docChanged) emit('update:modelValue', update.state.doc.toString())
        if (update.docChanged || update.selectionSet) {
          const { from, to } = update.state.selection.main
          emit('selection', { start: from, end: to })
        }
      }),
    ],
  })
  // Keep plain editing available while syntax support loads.
  Promise.all([import('@codemirror/lang-markdown'), import('@codemirror/language-data')])
    .then(([{ markdown, markdownLanguage }, { languages }]) => {
      const language = markdown({ base: markdownLanguage, codeLanguages: languages })
      view?.dispatch({ effects: StateEffect.appendConfig.of(language) })
    })
    .catch(() => console.warn('Markdown 高亮加载失败，可继续编辑。'))
})

watch(
  () => props.locked,
  (locked) => view.dispatch({ effects: lock.reconfigure(access(locked)) }),
)
watch(() => [props.suggestions, props.generating, props.active], draw, { deep: true })
watch(
  () => props.modelValue,
  (text) => {
    if (view.state.doc.toString() !== text) replace(text)
  },
)

function jump(pos) {
  view.dispatch({ effects: EditorView.scrollIntoView(pos, { y: 'center' }) })
}
function apply(changes, anchor) {
  view.dispatch({
    changes,
    selection: anchor == null ? undefined : { anchor },
    annotations: isolateHistory.of('full'),
    scrollIntoView: anchor != null,
  })
}
function replace(text) {
  apply({ from: 0, to: view.state.doc.length, insert: text })
}
function insertCode(language) {
  if (props.locked) return
  const { from, to } = view.state.selection.main
  const { content, cursor } = insertFence(view.state.doc.toString(), from, to, language)
  apply({ from: 0, to: view.state.doc.length, insert: content }, cursor)
  view.focus()
}
defineExpose({ insertCode, apply, replace, jump })
onBeforeUnmount(() => {
  view?.destroy()
  view = null
})
</script>

<template><div ref="host" class="writing-editor"></div></template>

<style scoped>
.writing-editor {
  min-width: 0;
}
.writing-editor :deep(.cm-editor) {
  height: max(420px, 55dvh);
  border: 1px solid var(--el-border-color);
  border-radius: 5px;
  overflow: hidden;
  font-size: 15px;
}
.writing-editor :deep(.cm-focused) {
  outline: none;
  border-color: var(--el-color-primary);
}
.writing-editor :deep(.cm-scroller) {
  font-family: Consolas, 'Microsoft YaHei', monospace;
  line-height: 1.85;
}
.writing-editor :deep(.cm-content) {
  padding-block: 12px;
}
.writing-editor :deep(.cm-line) {
  padding-inline: 14px;
}
.writing-editor :deep(.cm-gutters) {
  background: #f7f9fc;
  border-color: #e4e7ed;
  color: #8893a4;
}
.writing-editor :deep(.removed-text) {
  color: #9b252c;
  background: #ffe0df;
  text-decoration: line-through;
}
.writing-editor :deep(.insert-point) {
  background: #188345;
  color: white;
  font-weight: bold;
  border-radius: 3px;
}
.writing-editor :deep(.inline-change) {
  margin: 4px 10px 8px;
  padding: 8px 12px;
  background: #ecfbf1;
  border-left: 3px solid #79bc89;
  overflow-wrap: anywhere;
  white-space: pre-wrap;
}
.writing-editor :deep(.inline-change.current) {
  border-color: #188345;
}
.writing-editor :deep(.change-label) {
  color: #496352;
  font:
    13px/1.6 'Microsoft YaHei',
    sans-serif;
}
.writing-editor :deep(.addition) {
  color: #17623a;
}
.writing-editor :deep(.inline-change button) {
  color: #344254;
  background: white;
  border-radius: 4px;
  border: 1px solid #c6d6cf;
  padding: 4px 10px;
  margin: 6px 8px 0 0;
  cursor: pointer;
}
.writing-editor :deep(.inline-change button:last-child) {
  color: white;
  background: #188345;
}
</style>
