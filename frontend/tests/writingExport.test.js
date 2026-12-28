import assert from 'node:assert/strict'
import test from 'node:test'
import { createExport } from '../src/writingExport.js'

const draft = { title: '  阅读/笔记  ', content: '第一段\n\n  **第二段** & <示例>' }

test('TXT 保留原文，Markdown 将标题写成一级标题', async () => {
  const txt = await createExport(draft, 'txt')
  const md = await createExport(draft, 'md')
  assert.equal(txt.filename, '阅读_笔记.txt')
  assert.equal(md.filename, '阅读_笔记.md')
  assert.equal(await txt.blob.text(), '阅读/笔记\n\n' + draft.content)
  assert.equal(await md.blob.text(), '# 阅读/笔记\n\n' + draft.content)
})

test('无标题时使用默认文件名，正文前不插入空行', async () => {
  for (const format of ['txt', 'md']) {
    const { filename, blob } = await createExport({ ...draft, title: ' ' }, format)
    assert.equal(filename, '未命名文稿.' + format)
    assert.equal(await blob.text(), draft.content)
  }
})

test('标注门类后导出名称，原文和文件名保持不变', async () => {
  const marked = { ...draft, category: { cid: 5, name: '文学' } }
  for (const format of ['txt', 'md']) {
    const { filename, blob } = await createExport(marked, format)
    assert.equal(filename, '阅读_笔记.' + format)
    const title = format === 'md' ? '# 阅读/笔记' : '阅读/笔记'
    assert.equal(await blob.text(), title + '\n\n知识门类：文学\n\n' + draft.content)
  }
})

test('HTML 与 Markdown 对门类名称里的标签进行转义', async () => {
  const marked = { ...draft, title: '', category: { cid: 3, name: 'A & <B>' } }
  for (const format of ['html', 'md']) {
    const { blob } = await createExport(marked, format)
    assert.match(await blob.text(), /知识门类：A &amp; &lt;B&gt;/)
  }
})

test('HTML 将标题和正文中的标签作为文字显示', async () => {
  const { blob } = await createExport({
    title: '</title><script>alert(1)</script>', content: '<img src=x> & 文本',
  }, 'html')
  const html = await blob.text()
  assert.doesNotMatch(html, /<script|<img/i)
  assert.match(html, /<h1>&lt;\/title&gt;&lt;script&gt;/)
  assert.match(html, /&lt;img src=x&gt; &amp; 文本/)
})

test('DOCX 下载文件是包含 Word 正文和样式的压缩包', async () => {
  const { filename, blob } = await createExport(draft, 'docx')
  assert.equal(filename, '阅读_笔记.docx')
  assert.equal(blob.type, 'application/vnd.openxmlformats-officedocument.wordprocessingml.document')
  const bytes = Buffer.from(await blob.arrayBuffer())
  assert.equal(bytes.readUInt32LE(), 0x04034b50)
  assert.ok(bytes.includes('word/document.xml'))
  assert.ok(bytes.includes('word/styles.xml'))
})
