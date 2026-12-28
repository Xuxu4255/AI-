import test from 'node:test'
import assert from 'node:assert/strict'
import { checkSuggestion, reviewChanges } from '../src/writingReview.js'

const source = '😀甲乙丙'
const edits = [
  { start: 2, end: 3, original: '甲', text: '第一' },
  { start: 4, end: 5, original: '丙', text: '第三' },
]

test('接受第一处后用 UTF-16 映射剩余范围', () => {
  const { pending } = reviewChanges(source, edits, 0, true)
  assert.equal(pending[0].start, 5)
  assert.deepEqual(reviewChanges('😀第一乙丙', pending, 0, true).changes, [
    { from: 5, to: 6, insert: '第三' },
  ])
})

test('拒绝不会移动后续建议，全部接受使用同一基准', () => {
  assert.deepEqual(reviewChanges(source, edits, 0, false).pending, edits.slice(1))
  assert.deepEqual(reviewChanges(source, edits, null, false), { changes: [], pending: [] })
  assert.deepEqual(reviewChanges(source, edits, null, true).changes, [
    { from: 2, to: 3, insert: '第一' },
    { from: 4, to: 5, insert: '第三' },
  ])
})

test('过期、越界和重叠建议不会覆盖原文', () => {
  assert.throws(() => checkSuggestion(source, [], { ...edits[0], original: '旧' }))
  assert.throws(() => checkSuggestion(source, [], { start: 8, end: 8, original: '' }))
  assert.throws(() => checkSuggestion(source, edits, edits[0]))
  assert.throws(() => reviewChanges('😀另乙丙', edits, 0, true))
})
