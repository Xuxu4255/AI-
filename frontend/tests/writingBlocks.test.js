import assert from 'node:assert/strict'
import test from 'node:test'
import { highlightCode, insertFence, parseBlocks } from '../src/writingBlocks.js'
import { createExport } from '../src/writingExport.js'

test('保留正文、代码缩进和空行，支持多个不同围栏及 Windows 换行', () => {
  const input = '正文\r\n```Python\r\n  a = 1\r\n\r\n  print(a)\r\n```\r\n~~~js\nlet n\n~~~\n小结'
  assert.deepEqual(parseBlocks(input), [
    { type: 'text', language: '', text: '正文' },
    { type: 'code', language: 'python', text: '  a = 1\n\n  print(a)' },
    { type: 'code', language: 'js', text: 'let n' },
    { type: 'text', language: '', text: '小结' },
  ])
})

test('未闭合时预览到文末，行内反引号保持原文', () => {
  const [text, code] = parseBlocks('使用 `print`\n```python\nprint(42)\n~~~')
  assert.equal(text.text, '使用 `print`')
  assert.equal(code.text, 'print(42)\n~~~')
})

test('插入代码块时光标落在空行，选中代码包含反引号时使用更长围栏', () => {
  const inserted = insertFence('前后', 1, 1, 'js')
  assert.equal(inserted.content, '前\n```js\n\n```\n后')
  assert.equal(inserted.cursor, '前\n```js\n'.length)
  const selected = '```js\nconst a = 1\n```'
  const result = insertFence(selected, 0, selected.length, 'markdown')
  assert.equal(parseBlocks(result.content)[0].text, selected)
})

test('识别语言别名，未知语言回退为转义的文本', () => {
  assert.match(highlightCode({ language: 'js', text: 'const n = 1' }), /hljs-keyword/)
  assert.equal(highlightCode({ language: 'other', text: '<b>&' }), '&lt;b&gt;&amp;')
})

test('HTML 代码有高亮，正文、代码和语言标记中的 HTML 均不会执行', async () => {
  const content = '<script>\n```js\nconst s = "<img src=x>"\n```\n```<svg>\n<b>\n```'
  const { blob } = await createExport({ title: '代码', content }, 'html')
  const html = await blob.text()
  assert.match(html, /<pre><code><span class="hljs-keyword">const/)
  assert.match(html, /&lt;img src=x&gt;/)
  assert.doesNotMatch(html, /<script|<img|<svg|<b>/i)
})

test('MD 和 TXT 原样保留代码围栏和内容', async () => {
  const content = '```python\nif a:\n\tprint(a)\n```'
  for (const format of ['md', 'txt']) {
    const { blob } = await createExport({ title: '', content }, format)
    assert.equal(await blob.text(), content)
  }
})
