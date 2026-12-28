// All positions use UTF-16, as in CodeMirror. Apply accepted changes in a single transaction.
export function checkSuggestion(content, items, item) {
  if (
    !Number.isInteger(item.start) ||
    !Number.isInteger(item.end) ||
    item.start < 0 ||
    item.end < item.start ||
    item.end > content.length ||
    content.slice(item.start, item.end) !== item.original ||
    items.some(
      (other) => item.start === other.start || (item.start < other.end && other.start < item.end),
    )
  ) {
    throw new Error('修改位置已失效，请重新生成。')
  }
}

export function reviewChanges(content, items, index, accept) {
  const changes = []
  const pending = []
  let shift = 0
  for (const [i, item] of items.entries()) {
    if (index !== null && index !== i) {
      pending.push({ ...item, start: item.start + shift, end: item.end + shift })
    } else if (accept) {
      if (content.slice(item.start, item.end) !== item.original) throw new Error('原文已变化')
      changes.push({ from: item.start, to: item.end, insert: item.text })
      shift += item.text.length - (item.end - item.start)
    }
  }
  return { changes, pending }
}
