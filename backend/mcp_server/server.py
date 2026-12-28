from typing import Annotated, Literal

import jwt
from fastapi import HTTPException
from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from fastmcp.server.dependencies import get_http_headers
from pydantic import Field, StringConstraints, ValidationError

from app import APP_NAME
from app.ai import quizzes, retrieval
from app.ai.mcp_auth import tool_identity
from app.config import settings
from app.schemas.ai import Scope

server = FastMCP(APP_NAME)
PositiveId = Annotated[int, Field(gt=0)]
QueryText = Annotated[str, StringConstraints(min_length=1, max_length=500, strip_whitespace=True)]


def get_tool_identity() -> tuple[int, Scope]:
    headers = get_http_headers(include={"authorization"})
    try:
        return tool_identity(headers.get("authorization", ""))
    except (jwt.InvalidTokenError, ValidationError, ValueError, RuntimeError):
        raise ToolError("工具访问凭据无效") from None

 

@server.tool
def get_knowledge(knowledge_id: PositiveId) -> dict:
    """按编号读取当前资料范围内的原文和来源。"""
    uid, scope = get_tool_identity()
    try:
        return {"sources": retrieval.lookup(uid, scope, knowledge_id)}
    except HTTPException as exc:
        raise ToolError(str(exc.detail)) from None


@server.tool
def search_materials(
    query: QueryText,
    mode: Literal["semantic", "keyword"] = "semantic",
) -> dict:
    """在当前知识库范围检索资料，语义检索返回匹配的原文片段和出处。"""
    uid, scope = get_tool_identity()
    try:
        return {"sources": retrieval.search(uid, scope, query, mode=mode)}
    except HTTPException as exc:
        raise ToolError(str(exc.detail)) from None
    except Exception:
        raise ToolError("资料索引或 Embedding 服务暂不可用") from None


@server.tool
def generate_quiz(topic: QueryText, count: Annotated[int, Field(ge=1, le=8)] = 3) -> dict:
    """依据当前可读资料创建选择题，返回试卷编号和选项。"""
    uid, scope = get_tool_identity()
    try:
        result = quizzes.generate(uid, scope, topic, count)
    except HTTPException as exc:
        raise ToolError(str(exc.detail)) from None
    except Exception:
        raise ToolError("出题服务暂不可用或模型没有返回有效题目") from None
    return {"quiz": result} if "id" in result else result


@server.tool
def reindex_knowledge(knowledge_id: PositiveId) -> dict:
    """手动重建当前用户有权维护的知识索引。"""
    uid, scope = get_tool_identity()
    try:
        return {"knowledge_id": retrieval.reindex(uid, scope, knowledge_id), "index_status": "ready"}
    except HTTPException as exc:
        raise ToolError(str(exc.detail)) from None
    except Exception:
        raise ToolError("重建索引失败，请检查 Embedding 服务") from None


if __name__ == "__main__":
    server.run(transport="http", host=settings.MCP_HOST, port=settings.MCP_PORT, stateless_http=True)
