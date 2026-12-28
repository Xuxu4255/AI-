"""Loopback-only writing tools. The API supplies the snapshot, never the language model."""
from fastmcp import FastMCP
from fastmcp.exceptions import ToolError

from app.config import settings
from app.schemas.writing import Edit, Snapshot
from writing_mcp_server.auth import authorize
from writing_mcp_server.document import propose, section_range, structure

server = FastMCP('Writing')


@server.tool
def get_document_info(document: Snapshot) -> dict:
    authorize()
    start, end = document.selection()
    return dict(title=document.title, category=document.category, length=len(document.content),
                selected=end - start, version=document.version, cursor_at_end=end == len(document.content))


@server.tool
def get_document(document: Snapshot) -> dict:
    authorize()
    return dict(text=document.content)


@server.tool
def get_selection(document: Snapshot) -> dict:
    authorize()
    start, end = document.selection()
    return dict(text=document.content[start:end])


@server.tool
def get_cursor_context(document: Snapshot) -> dict:
    authorize()
    start, end = document.selection()
    return dict(before=document.content[max(0, start - 850):start], after=document.content[end:end + 850])


@server.tool
def get_outline(document: Snapshot) -> dict:
    authorize()
    headings, _ = structure(document.content)
    return dict(headings=headings[:150])


@server.tool
def get_section(document: Snapshot, index: int) -> dict:
    authorize()
    try:
        start, end = section_range(document.content, index)
    except ValueError as exc:
        raise ToolError(str(exc)) from None
    return dict(text=document.content[start:end])


@server.tool
def get_code_blocks(document: Snapshot, index: int = 0) -> dict:
    authorize()
    _, blocks = structure(document.content)
    cursor = document.selection()[1]
    return dict(blocks=[dict(index=b['index'], language=b['language'],
                             at_cursor=b['start'] <= cursor <= b['end'],
                             text=document.content[b['start']:b['end']])
                        for b in blocks if not index or b['index'] == index][:80])


@server.tool
def search_document(document: Snapshot, query: str) -> dict:
    authorize()
    if not query or len(query) > 200:
        raise ToolError('搜索文字需为 1 至 200 字')
    matches = []
    pos = 0
    while len(matches) < 12:
        start = document.content.find(query, pos)
        if start < 0:
            break
        pos = start + len(query)
        matches.append(document.content[max(0, start - 100):pos + 100])
    return dict(matches=matches)


def register_proposal(name, operation):
    @server.tool(name=name)
    def proposal(document: Snapshot, edits: list[Edit]) -> dict:
        authorize(edit=True)
        if operation and (len(edits) != 1 or edits[0].operation != operation):
            raise ToolError('操作类型不匹配')
        try:
            return propose(document, edits)
        except ValueError as exc:
            raise ToolError(str(exc)) from None


for action in ('insert', 'replace', 'delete', 'append', 'code'):
    register_proposal('propose_code_edit' if action == 'code' else 'propose_' + action, action)
register_proposal('propose_batch_edits', None)


if __name__ == '__main__':
    server.run(transport='http', host='127.0.0.1', port=settings.WRITING_MCP_PORT, stateless_http=True)
