import { readTable, readMindmap } from './writingStructures.js'
import hljs from 'highlight.js/lib/common'

hljs.registerAliases('vue', { languageName: 'xml' })

export function escapeHtml(text) {
  return text.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
}

// A fenced block owns its contents, even if they look like a table.
export function parseBlocks(content, ranges) {
  const blocks = []
  let fence = ''
  let fenceStart
  let language = ''
  let lines = []
  function flush() {
    if (fence || lines.length) {
      const text = lines.join('\n')
      const root = language === 'mindmap' && readMindmap(text)
      if (root) blocks.push({ type: 'mindmap', root })
      else blocks.push({ type: fence ? 'code' : 'text', language, text })
    }
    lines = []
  }
  const source = content.split(/\r\n?|\n/)
  for (let i = 0; i < source.length; i++) {
    const line = source[i]
    if (fence) {
      const end = line.match(/^ {0,3}(`{3,}|~{3,})[ \t]*$/)
      if (end && end[1][0] === fence[0] && end[1].length >= fence.length) {
        flush()
        ranges?.push({ start: fenceStart, end: i, type: blocks.at(-1).type })
        fence = ''
        language = ''
      } else {
        lines.push(line)
      }
      continue
    }
    const start = line.match(/^ {0,3}(`{3,}|~{3,})(.*)$/)
    if (!start || (start[1][0] === '`' && start[2].includes('`'))) {
      const table = readTable(source, i)
      if (table) {
        flush()
        blocks.push(table)
        ranges?.push({ start: i, end: i + table.rows.length + 1, type: 'table' })
        i += table.rows.length + 1
      } else lines.push(line)
      continue
    }
    flush()
    fence = start[1]
    fenceStart = i
    const label = start[2].trim().split(/\s+/, 1)[0]
    language = /^[\w.+#-]{1,40}$/.test(label) ? label.toLowerCase() : ''
  }
  flush()
  if (fence)
    ranges?.push({ start: fenceStart, end: source.length - 1, type: blocks.at(-1).type, fence })
  return blocks
}

// CodeMirror uses LF offsets. Keep an existing table or fenced block intact
// when the caret is inside it, and separate adjacent Markdown tables.
export function structureInsertion(content, cursor, source) {
  const ranges = []
  parseBlocks(content, ranges)
  const line = content.slice(0, cursor).split('\n').length - 1
  let from = cursor
  let closing = ''
  let index = 0
  for (const range of ranges) {
    if (range.start > line || (range.start === line && (!cursor || content[cursor - 1] === '\n')))
      break
    if (range.type !== 'code') index++
    if (line <= range.end) {
      from = content
        .split('\n')
        .slice(0, range.end + 1)
        .join('\n').length
      if (range.fence) closing = '\n' + range.fence
      break
    }
  }
  const before = content.slice(0, from) + closing
  const after = content.slice(from)
  const prefix = !before || before.endsWith('\n\n') ? '' : before.endsWith('\n') ? '\n' : '\n\n'
  const suffix = !after
    ? '\n'
    : after.startsWith('\n\n')
      ? ''
      : after.startsWith('\n')
        ? '\n'
        : '\n\n'
  return { from, insert: closing + prefix + source + suffix, index }
}

export function highlightCode({ text, language }) {
  if (!language || !hljs.getLanguage(language)) return escapeHtml(text)
  return hljs.highlight(text, { language, ignoreIllegals: true }).value
}

export function insertFence(content, start, end, language) {
  const selected = content.slice(start, end)
  // Allow snippets that demonstrate shorter Markdown fences.
  let fence = '```'
  for (const match of selected.matchAll(/`{3,}/g)) {
    if (match[0].length >= fence.length) fence = match[0] + '`'
  }
  const before = content.slice(0, start)
  const after = content.slice(end)
  const prefix = before + (before && !before.endsWith('\n') ? '\n' : '') + fence + language + '\n'
  const suffix =
    (selected.endsWith('\n') ? '' : '\n') + fence + (after.startsWith('\n') ? '' : '\n')
  return { content: prefix + selected + suffix + after, cursor: prefix.length + selected.length }
}

// The only user-controlled HTML content here is escaped text. Alignment is
// derived from the delimiter row, never from raw cell contents.
export function structureHtml(block) {
  if (block.type === 'table') {
    const row = (values, tag) =>
      '<tr>' +
      values
        .map(
          (value, i) =>
            `<${tag} style="text-align:${block.align[i]}">${escapeHtml(value)}</${tag}>`,
        )
        .join('') +
      '</tr>'
    return `<table><thead>${row(block.header, 'th')}</thead><tbody>${block.rows.map((values) => row(values, 'td')).join('')}</tbody></table>`
  }
  const brace =
    '<span class="map-brace" aria-hidden="true"><svg viewBox="0 0 30 100" preserveAspectRatio="none"><path d="M29 1 Q15 1 15 13 V40 Q15 50 1 50 Q15 50 15 60 V87 Q15 99 29 99" fill="none" stroke="currentColor" stroke-width="1.8" vector-effect="non-scaling-stroke"/></svg></span>'
  function branch(node) {
    const children = node.children.length
      ? brace + '<ul>' + node.children.map(branch).join('') + '</ul>'
      : ''
    return '<li><span class="map-label">' + escapeHtml(node.label) + '</span>' + children + '</li>'
  }
  return '<ul class="brace-map" aria-label="括号式思维导图">' + branch(block.root) + '</ul>'
}
