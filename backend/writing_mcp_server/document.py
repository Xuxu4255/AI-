"""Resolve Markdown regions in an immutable snapshot, never by model-generated offsets."""
import re

from app.schemas.writing import Edit, Snapshot


def structure(text):
    headings, blocks = [], []
    pos = 0
    fence = None
    for line in text.splitlines(keepends=True):
        clean = line.rstrip('\r\n')
        if fence:
            closing = re.fullmatch(r' {0,3}(\x60{3,}|~{3,})[ \t]*', clean)
            if closing and closing[1].startswith(fence):
                blocks[-1]['end'] = pos + len(clean)
                fence = None
        elif opening := re.match(r' {0,3}(\x60{3,}|~{3,})(.*)', clean):
            fence = opening[1]
            blocks.append(dict(index=len(blocks) + 1, start=pos, end=len(text),
                               language=opening[2].strip()[:40]))
        elif heading := re.match(r' {0,3}(#{1,6})\s+(.+)', clean):
            headings.append(dict(index=len(headings) + 1, start=pos, level=len(heading[1]),
                                 title=heading[2][:180]))
        pos += len(line)
    return headings, blocks


def section_range(text, index):
    headings, _ = structure(text)
    if not 1 <= index <= len(headings):
        raise ValueError('找不到章节')
    heading = headings[index - 1]
    end = next((item['start'] for item in headings[index:] if item['level'] <= heading['level']), len(text))
    return heading['start'], len(text[:end].rstrip('\n'))


def resolve(doc: Snapshot, edit: Edit):
    text = doc.content
    start, end = doc.selection()
    if edit.operation == 'append':
        start = end = len(text)
    elif edit.operation == 'insert':
        start = end
    elif edit.target == 'document':
        start, end = 0, len(text)
    elif edit.target == 'section':
        start, end = section_range(text, edit.index)
    elif edit.target == 'block':
        _, blocks = structure(text)
        if edit.index > len(blocks):
            raise ValueError('找不到代码块')
        block = blocks[edit.index - 1]
        start, end = block['start'], block['end']
    elif edit.target == 'match':
        start = text.find(edit.match)
        if not edit.match or start < 0 or text.find(edit.match, start + 1) >= 0:
            raise ValueError('目标原文不存在或不唯一，请选中要修改的文字')
        end = start + len(edit.match)
    elif edit.target == 'cursor':
        start = end
    if start == end and edit.operation in ('replace', 'delete'):
        raise ValueError('没有可替换的原文，请先选中文字')
    return dict(start=doc.position(start), end=doc.position(end), original=text[start:end],
                operation=edit.operation, instruction=edit.instruction, version=doc.version)


def propose(doc: Snapshot, edits: list[Edit]):
    if not 1 <= len(edits) <= 8:
        raise ValueError('每轮可处理 1 至 8 处修改')
    items = sorted((resolve(doc, edit) for edit in edits), key=lambda item: item['start'])
    for a, b in zip(items, items[1:]):
        if a['end'] > b['start'] or a['start'] == b['start']:
            raise ValueError('修改范围重叠，请拆分任务')
    return {'edits': items}
