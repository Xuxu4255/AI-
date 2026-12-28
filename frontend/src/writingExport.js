import { escapeHtml, highlightCode, parseBlocks, structureHtml } from './writingBlocks.js'

function fileStem(title) {
  const cleaned = title.replace(/[\\/:*?"<>|\x00-\x1f]/g, '_')
  const stem = Array.from(cleaned).slice(0, 80).join('').replace(/[. ]+$/, '') || '未命名文稿'
  return /^(con|prn|aux|nul|com[1-9]|lpt[1-9])(\.|$)/i.test(stem) ? '_' + stem : stem
}

function htmlBlock(block) {
  if (block.type === 'text') return `<div class="content">${escapeHtml(block.text)}</div>`
  if (block.type === 'table' || block.type === 'mindmap')
    return `<div class="structure">${structureHtml(block)}</div>`
  return `<figure><figcaption>${escapeHtml(block.language || '纯文本')}</figcaption>
<pre><code>${highlightCode(block)}</code></pre></figure>`
}

function htmlDocument(title, content, categoryLine) {
  const heading = escapeHtml(title)
  return `<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>${heading || '未命名文稿'}</title>
  <style>
    body { max-width: 42em; margin: auto; padding: 2em 1.25em; color: #303133;
      font: 17px/1.85 "Microsoft YaHei", sans-serif; overflow-wrap: anywhere; }
    h1 { font-size: 1.6em; line-height: 1.4; }
    .content { white-space: pre-wrap; }
    .structure { overflow: auto; margin: 1em 0; }
    table { border-collapse: collapse; width: 100%; }
    th, td { min-width: 5em; padding: 6px 12px; border: 1px solid #dae2ed; white-space: pre-wrap; }
    th, .map-label { background: #edf4fc; color: #245b9f; }
    .brace-map, .brace-map ul { display: grid; padding: 0; gap: 10px; margin: 0; }
    ul.brace-map { width: max-content; margin: auto; }
    .brace-map li { display: flex; align-items: center; gap: 9px; }
    .map-label { max-width: 15em; padding: 4px 12px; border-radius: 6px; white-space: pre-wrap; }
    .brace-map > li > .map-label { font-weight: bold; background: #245b9f; color: white; }
    .map-brace { position: relative; align-self: stretch; width: 24px; color: #447bc1; }
    .map-brace svg { position: absolute; width: 100%; height: 100%; }
    figure { margin: 1em 0; border: 1px solid #dcdfe6; border-radius: 6px; overflow: hidden; }
    figcaption { padding: 4px 12px; background: #eef1f6; font-size: 14px; }
    pre { margin: 0; padding: 14px; background: #f8fafc; overflow-x: auto; tab-size: 4; }
    code { font: 14px/1.65 Consolas, monospace; }
    .hljs-keyword, .hljs-tag, .hljs-selector-tag { color: #b4233b; }
    .hljs-title, .hljs-built_in, .hljs-type { color: #6639ba; }
    .hljs-attr, .hljs-number, .hljs-literal { color: #0550ae; }
    .hljs-string, .hljs-regexp { color: #0a5d3c; }
    .hljs-comment { color: #59636e; font-style: italic; }
    @media print { pre { white-space: pre-wrap; } }
  </style>
</head>
<body>
  <article>
    ${heading ? `<h1>${heading}</h1>` : ''}
    ${categoryLine ? `<p>${escapeHtml(categoryLine)}</p>` : ''}
    ${parseBlocks(content).map(htmlBlock).join('\n')}
  </article>
</body>
</html>`
}

async function wordDocument(title, content, categoryLine) {
  const { Document, HeadingLevel, Packer, Paragraph, TextRun, Table, TableRow, TableCell, WidthType } = await import('docx')
  const inch = 1440 // Word 页面尺寸以缇为单位
  const children = []
  if (title) children.push(new Paragraph({ heading: HeadingLevel.TITLE, text: title }))
  if (categoryLine) children.push(new Paragraph({ text: categoryLine, keepNext: true }))
  const codeFont = { ascii: 'Consolas', hAnsi: 'Consolas', eastAsia: '宋体' }
  function addBranch(node, depth = 0) {
    children.push(new Paragraph({
      indent: { left: depth * 300 },
      keepNext: node.children.length > 0,
      children: [new TextRun({
        text: (depth ? '•  ' : '') + node.label,
        bold: depth < 2,
        color: depth < 2 ? '245B9F' : '303133',
      })],
    }))
    for (const child of node.children) addBranch(child, depth + 1)
  }
  for (const block of parseBlocks(content)) {
    if (block.type === 'table') {
      const width = Math.floor((6.5 * inch) / block.header.length)
      children.push(new Table({
        width: { size: 100, type: WidthType.PERCENTAGE },
        columnWidths: block.header.map(() => width),
        rows: [block.header, ...block.rows].map((row, i) => new TableRow({
          tableHeader: i === 0,
          children: row.map((text, j) => new TableCell({
            shading: i ? undefined : { fill: 'EDF4FC' },
            children: [new Paragraph({
              alignment: block.align[j],
              children: [new TextRun({ text, bold: i === 0 })],
            })],
          })),
        })),
      }))
      continue
    }
    if (block.type === 'mindmap') {
      addBranch(block.root)
      continue
    }
    if (block.type === 'text') {
      for (const line of block.text.split('\n')) children.push(new Paragraph({ text: line }))
      continue
    }
    children.push(new Paragraph({
      keepNext: true, shading: { fill: 'E5EAF1' }, spacing: { before: 100, after: 0 },
      children: [new TextRun({ text: block.language || '纯文本', bold: true, size: 20, font: codeFont })],
    }))
    const lines = block.text.split('\n')
    lines.forEach((line, index) => {
      children.push(new Paragraph({
        shading: { fill: 'F4F6F9' }, spacing: { before: 0, after: index === lines.length - 1 ? 120 : 0 },
        children: [new TextRun({ text: line.replaceAll('\t', '    '), font: codeFont, size: 21 })],
      }))
    })
  }
  const font = { ascii: 'Times New Roman', hAnsi: 'Times New Roman', eastAsia: '宋体' }
  const document = new Document({
    title,
    styles: {
      default: {
        document: {
          run: { font, size: 24 },
          paragraph: { spacing: { line: 264, after: 120 } },
        },
        title: {
          run: { font, size: 36, bold: true, color: '000000' },
          paragraph: { keepNext: true, spacing: { after: 240 } },
        },
      },
    },
    sections: [{
      properties: {
        page: {
          size: { width: 8.5 * inch, height: 11 * inch },
          margin: { top: inch, right: inch, bottom: inch, left: inch },
        },
      },
      children,
    }],
  })
  return Packer.toBlob(document)
}

export async function createExport({ title, content, category }, format) {
  title = title.trim()
  const categoryLine = category?.name ? '知识门类：' + category.name.replace(/[\r\n]+/g, ' ') : ''
  let blob
  switch (format) {
    case 'txt':
    case 'md': {
      const heading = format === 'md' ? '# ' + title : title
      const type = format === 'md' ? 'text/markdown' : 'text/plain'
      const label = format === 'md' ? escapeHtml(categoryLine).replace(/[\\*_`[\]~]/g, '\\$&') : categoryLine
      blob = new Blob([title ? heading + '\n\n' : '', label ? label + '\n\n' : '', content], {
        type: type + ';charset=utf-8',
      })
      break
    }
    case 'html':
      blob = new Blob([htmlDocument(title, content, categoryLine)], { type: 'text/html;charset=utf-8' })
      break
    case 'docx':
      blob = await wordDocument(title, content, categoryLine)
      break
    default:
      throw new Error('不支持的导出格式')
  }
  return { filename: fileStem(title) + '.' + format, blob }
}
