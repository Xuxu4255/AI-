import uuid

from langchain_core.messages import ToolMessage
from langchain_mcp_adapters.client import MultiServerMCPClient

from app.ai.mcp_auth import tool_headers
from app.config import settings
from app.schemas.ai import Scope

AGENT_TOOLS = {"get_knowledge", "search_materials", "generate_quiz"}


async def load_tools(uid: int, scope: Scope) -> dict:
    client = MultiServerMCPClient({
        "knowledge": {
            "transport": "streamable_http",
            "url": settings.MCP_URL,
            "headers": tool_headers(uid, scope),
        },
    })
    return {tool.name: tool for tool in await client.get_tools()}


def tool_payload(message: ToolMessage) -> dict:
    artifact = message.artifact or {}
    return artifact.get("structured_content", {})


async def call_tool(tool, args: dict) -> ToolMessage:
    return await tool.ainvoke({
        "type": "tool_call", "name": tool.name, "args": args, "id": uuid.uuid4().hex,
    })
