import hljs from 'highlight.js/lib/common'

hljs.registerAliases('vue', { languageName: 'xml' })

export function escapeHtml(text) {
  return text.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
}

// Only fenced code is formatted. Leave all other text, including HTML, literal.
export function parseBlocks(content) {
  const blocks = []
  let fence = ''
  let language = ''
  let lines = []
  function flush() {
    if (fence || lines.length) {
      blocks.push({ type: fence ? 'code' : 'text', language, text: lines.join('\n') })
    }
    lines = []
  }
  for (const line of content.split(/\r\n?|\n/)) {
    if (fence) {
      const end = line.match(/^ {0,3}(`{3,}|~{3,})[ \t]*$/)
      if (end && end[1][0] === fence[0] && end[1].length >= fence.length) {
        flush()
        fence = ''
        language = ''
      } else {
        lines.push(line)
      }
      continue
    }
    const start = line.match(/^ {0,3}(`{3,}|~{3,})(.*)$/)
    if (!start || (start[1][0] === '`' && start[2].includes('`'))) {
      lines.push(line)
      continue
    }
    flush()
    fence = start[1]
    const label = start[2].trim().split(/\s+/, 1)[0]
    language = /^[\w.+#-]{1,40}$/.test(label) ? label.toLowerCase() : ''
  }
  flush()
  return blocks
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
  const suffix = (selected.endsWith('\n') ? '' : '\n') + fence + (after.startsWith('\n') ? '' : '\n')
  return { content: prefix + selected + suffix + after, cursor: prefix.length + selected.length }
}
