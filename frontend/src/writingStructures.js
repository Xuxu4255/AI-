// Keep literal pipes and backslashes round-trippable in Markdown cells.
export function tableSource(rows) {
  const lines = rows.map(
    (row) => '| ' + row.map((cell) => cell.trim().replace(/[\\|]/g, '\\$&')).join(' | ') + ' |',
  )
  lines.splice(1, 0, '| ' + rows[0].map(() => '---').join(' | ') + ' |')
  return lines.join('\n')
}

function cells(line) {
  if (!line?.includes('|')) return null
  const source = line.trim()
  const parts = []
  let cell = ''
  for (let i = source.startsWith('|') ? 1 : 0; i < source.length; i++) {
    const char = source[i]
    if (char === '\\' && ['\\', '|'].includes(source[i + 1])) cell += source[++i]
    else if (char === '|') {
      parts.push(cell.trim())
      cell = ''
    } else cell += char
  }
  if (cell || !source.endsWith('|')) parts.push(cell.trim())
  return parts.length ? parts : null
}

export function readTable(lines, index) {
  if (!lines[index].includes('|') || !lines[index + 1]?.includes('-')) return null
  const rules = cells(lines[index + 1])
  if (!rules || !rules.every((rule) => /^:?-+:?$/.test(rule))) return null
  const header = cells(lines[index])
  if (header?.length !== rules.length) return null
  const align = rules.map((rule) =>
    rule.endsWith(':') ? (rule.startsWith(':') ? 'center' : 'right') : 'left',
  )
  const rows = []
  for (let i = index + 2; i < lines.length; i++) {
    const row = cells(lines[i])
    if (row?.length !== header.length) break
    rows.push(row)
  }
  return { type: 'table', header, align, rows }
}

export function readMindmap(source) {
  const path = []
  for (const line of source.split(/\r\n?|\n/)) {
    if (!line.trim()) continue
    const indent = line.match(/^[ \t]*/)[0].replaceAll('\t', '  ').length
    const label = line.trim()
    if (path.length && !indent) return null
    while (path.length && path.at(-1).indent >= indent) path.pop()
    if (indent && !path.length) return null
    if (path.length >= 32) return null
    const node = { label, children: [] }
    if (path.length) path.at(-1).node.children.push(node)
    path.push({ indent, node })
  }
  return path[0]?.node || null
}
