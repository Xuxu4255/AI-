import assert from 'node:assert/strict'
import test from 'node:test'
import { parseBlocks, structureInsertion, structureHtml } from '../src/writingBlocks.js'
import { tableSource, readMindmap } from '../src/writingStructures.js'
import { createExport } from '../src/writingExport.js'

const table = tableSource([
  ['学科', '内容'],
  ['数学', 'A|B'],
  ['路径', 'C:\\新建'],
])
const map = '```mindmap\n学科\n  数学\n    代数\n    几何\n  语言\n```'

test('表格在正文中保留空格、转义竖线、反斜线和列对齐', () => {
  const blocks = parseBlocks('开始\r\n' + table + '\n结束')
  assert.deepEqual(
    blocks.map((b) => b.type),
    ['text', 'table', 'text'],
  )
  assert.deepEqual(blocks[1].rows, [
    ['数学', 'A|B'],
    ['路径', 'C:\\新建'],
  ])
  const [aligned] = parseBlocks('甲 | 乙 | 丙\r\n:---|:---:|---:\r\n1|2|3')
  assert.deepEqual(aligned.align, ['left', 'center', 'right'])
  assert.equal(parseBlocks('| 甲 | 乙 |\n| --- |')[0].type, 'text')
  assert.deepEqual(parseBlocks(tableSource([['标题'], ['']]))[0].rows, [['']])
})

test('导图按缩进分组，错误大纲退回原文，代码块内部不解析表格', () => {
  const [block, code] = parseBlocks(map + '\n~~~markdown\n' + table + '\n~~~')
  assert.equal(block.root.children[0].children[1].label, '几何')
  assert.equal(block.root.children[1].label, '语言')
  assert.equal((structureHtml(block).match(/<svg/g) || []).length, 2)
  assert.equal(code.type, 'code')
  assert.equal(code.text, table)
  assert.equal(readMindmap('主题\n\t下级').children[0].label, '下级')
  assert.equal(readMindmap('  无主题'), null)
  assert.equal(parseBlocks('```mindmap\n甲\n乙\n```')[0].type, 'code')
})

function add(content, pos, source) {
  const { from, insert, index } = structureInsertion(content, pos, source)
  const result = content.slice(0, from) + insert + content.slice(from)
  const blocks = parseBlocks(result).filter((b) => b.type !== 'text')
  assert.equal(blocks.filter((b) => b.type !== 'code')[index].type, parseBlocks(source)[0].type)
  return blocks
}

test('从代码内部或未闭合围栏插入结构，保留原代码与后文', () => {
  for (const ending of ['\n```\n结尾', '']) {
    const [code, inserted] = add('```js\nlet a = 1' + ending, 8, table)
    assert.equal(code.text, 'let a = 1')
    assert.equal(inserted.type, 'table')
  }
  assert.deepEqual(
    add(table, 4, table).map((b) => b.type),
    ['table', 'table'],
  )
  assert.deepEqual(
    add(map, 0, table).map((b) => b.type),
    ['table', 'mindmap'],
  )
  assert.deepEqual(
    add(map, 15, table).map((b) => b.type),
    ['mindmap', 'table'],
  )
})

test('HTML 保留括号和表格，节点和单元格中的 HTML 均按文字导出', async () => {
  const content =
    table.replace('数学', '<img src=x>') + '\n' + map.replace('代数', '<script>alert(1)</script>')
  const draft = { title: '', content }
  const html = await (await createExport(draft, 'html')).blob.text()
  assert.match(html, /<table>/)
  assert.match(html, /class="brace-map"/)
  assert.match(html, /&lt;script&gt;/)
  assert.doesNotMatch(html, /<script|<img/i)
  for (const format of ['md', 'txt']) {
    assert.equal(await (await createExport(draft, format)).blob.text(), content)
  }
  const { blob } = await createExport(draft, 'docx')
  assert.ok(Buffer.from(await blob.arrayBuffer()).includes('word/document.xml'))
})
