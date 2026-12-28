function fileStem(title) {
  const cleaned = title.replace(/[\\/:*?"<>|\x00-\x1f]/g, '_')
  const stem = Array.from(cleaned).slice(0, 80).join('').replace(/[. ]+$/, '') || '未命名文稿'
  return /^(con|prn|aux|nul|com[1-9]|lpt[1-9])(\.|$)/i.test(stem) ? '_' + stem : stem
}

function escapeHtml(text) {
  return text.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
}

function htmlDocument(title, content) {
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
  </style>
</head>
<body>
  <article>
    ${heading ? `<h1>${heading}</h1>` : ''}
    <div class="content">${escapeHtml(content)}</div>
  </article>
</body>
</html>`
}

async function wordDocument(title, content) {
  const { Document, HeadingLevel, Packer, Paragraph } = await import('docx')
  const inch = 1440 // Word 页面尺寸以缇为单位
  const children = []
  if (title) children.push(new Paragraph({ heading: HeadingLevel.TITLE, text: title }))
  if (content) {
    for (const line of content.split(/\r\n?|\n/)) children.push(new Paragraph({ text: line }))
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

export async function createExport({ title, content }, format) {
  title = title.trim()
  let blob
  switch (format) {
    case 'txt':
    case 'md': {
      const heading = format === 'md' ? '# ' + title : title
      const type = format === 'md' ? 'text/markdown' : 'text/plain'
      blob = new Blob([title ? heading + '\n\n' : '', content], { type: type + ';charset=utf-8' })
      break
    }
    case 'html':
      blob = new Blob([htmlDocument(title, content)], { type: 'text/html;charset=utf-8' })
      break
    case 'docx':
      blob = await wordDocument(title, content)
      break
    default:
      throw new Error('不支持的导出格式')
  }
  return { filename: fileStem(title) + '.' + format, blob }
}
