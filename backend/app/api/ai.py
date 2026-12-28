# 注册知识助手的会话、流式聊天、搜索和测验接口
import asyncio
import logging
from time import monotonic

from fastapi import APIRouter, Depends, HTTPException
from fastapi.sse import EventSourceResponse, ServerSentEvent
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app import security
from app.ai import agent, retrieval
from app.ai.mcp_client import call_tool, load_tools, tool_payload
from app.ai.model import ModelUnavailable
from app.ai.quizzes import public_quiz
from app.config import settings
from app.database import SessionLocal, get_db
from app.models import Conversation, Quiz, User
from app.schemas.ai import ChatInput, QuizSubmit, Scope, SearchInput
from app.services.spaces import get_item

router = APIRouter(prefix="/api/ai", tags=["知识助手"])
compatibility_router = APIRouter(prefix="/api", include_in_schema=False)
logger = logging.getLogger(__name__)


def serialize_source(source: dict) -> dict:
    return {key: value for key, value in source.items() if key != "revision"}


def readable_history(uid: int, messages: list[dict]) -> list[dict]:
    readable = []
    for message in messages:
        try:
            sources = message.get("sources", [])
            allowed = not sources or retrieval.revisions_valid(
                uid, Scope.model_validate(message.get("scope", {})), sources,
            )
            quiz_id = message.get("quiz_id")
            if allowed and quiz_id:
                with SessionLocal() as db:
                    get_owned_quiz(quiz_id, uid, db)
        except HTTPException:
            allowed = False
        if allowed:
            readable.append(message)
        elif message["role"] == "assistant" and readable and readable[-1]["role"] == "user":
            readable.pop()
    return readable


def get_owned_conversation(db: Session, uid: int, conversation_id: str) -> Conversation:
    result = db.scalar(select(Conversation).where(
        Conversation.id == conversation_id, Conversation.owner_id == uid,
    ))
    if result is None:
        raise HTTPException(404, "会话不存在")
    return result


def load_conversation_state(uid: int, data: ChatInput):
    with SessionLocal() as db:
        if data.conversation_id:
            conversation = get_owned_conversation(db, uid, data.conversation_id)
            return conversation.id, conversation.turns, conversation.messages
    return None, 0, []


def complete_conversation(uid, conversation_id, version, history, data, text, sources, quiz_id):
    messages = [
        *history,
        {"role": "user", "text": data.message},
        {
            "role": "assistant", "text": text, "sources": sources,
            "scope": data.scope.model_dump(), "quiz_id": quiz_id,
        },
    ][-60:]
    with SessionLocal() as db:
        if conversation_id is None:
            row = Conversation(owner_id=uid, title=data.message[:80], turns=1, messages=messages)
            db.add(row)
            db.commit()
            return row.id
        changed = db.execute(update(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.owner_id == uid,
            Conversation.turns == version,
        ).values(messages=messages, turns=version + 1))
        if changed.rowcount != 1:
            raise HTTPException(409, "这个会话已被另一个请求更新，请刷新后重试")
        db.commit()
        return conversation_id


def is_chat_model_configured() -> bool:
    return bool(settings.LLM_API_KEY and settings.LLM_API_KEY.get_secret_value())


# 返回知识助手使用的模型，以及是否已配置模型密钥
@router.get("/status")
def status(user: User = Depends(security.get_current_user)):
    return {
        "model": settings.LLM_MODEL,
        "profile": settings.LLM_PROFILE,
        "configured": is_chat_model_configured(),
        "embedding": settings.EMBEDDING_PROVIDER,
    }


# 列出当前用户的助手会话
@router.get("/conversations")
def conversations(user: User = Depends(security.get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Conversation).where(Conversation.owner_id == user.uid)
                      .order_by(Conversation.title, Conversation.id).limit(100))
    return {"items": [{"id": row.id, "title": row.title} for row in rows]}


# 读取指定会话及其历史消息
@router.get("/conversations/{conversation_id}")
def conversation(conversation_id: str, user: User = Depends(security.get_current_user),
                 db: Session = Depends(get_db)):
    row = get_owned_conversation(db, user.uid, conversation_id)
    messages = readable_history(user.uid, row.messages)
    return {"messages": [
        {
            "role": message["role"], "text": message["text"], "quiz_id": message.get("quiz_id"),
            "sources": [serialize_source(source) for source in message.get("sources", [])],
        }
        for message in messages
    ]}


# 在指定范围内检索知识库资料
@router.post("/search")
async def search(data: SearchInput, user: User = Depends(security.get_current_user)):
    try:
        tools = await load_tools(user.uid, data.scope)
        result = await call_tool(tools["search_materials"], {"query": data.query, "mode": data.mode})
    except Exception:
        raise HTTPException(503, "资料检索服务暂不可用") from None
    if result.status == "error":
        raise HTTPException(503, "资料检索失败，请检查知识库和 Embedding 服务")
    sources = tool_payload(result).get("sources", [])
    if not await run_in_threadpool(retrieval.revisions_valid, user.uid, data.scope, sources):
        raise HTTPException(409, "参考资料已变化，请重新检索")
    return {"sources": [serialize_source(source) for source in sources]}


def unique_sources(sources: list[dict]) -> list[dict]:
    distinct = {}
    for source in sources:
        key = (source["knowledge_id"], source["position"])
        distinct.setdefault(key, source)
    return list(distinct.values())[:8]


async def prepare_chat(data: ChatInput, user: User = Depends(security.get_current_user)):
    uid = user.uid
    conversation_id, version, history = await run_in_threadpool(load_conversation_state, uid, data)
    if not is_chat_model_configured():
        raise HTTPException(503, "请在后端配置 LLM_API_KEY 后重试")
    return data, uid, conversation_id, version, history


# 处理聊天消息，通过 SSE 流式返回回答
@router.post("/chat/stream", response_class=EventSourceResponse)

#把请求准备好
async def chat_stream(run=Depends(prepare_chat)):
    data, uid, conversation_id, version, history = run
    async def events():
        sources, quizzes, parts = [], [], []
        try:
            async with asyncio.timeout(110):
                history_for_model = await run_in_threadpool(readable_history, uid, history)

                #把进度一条一条发给前端
                yield ServerSentEvent(event="status", data={"message": "正在处理请求"})
                if data.mode == "quiz":
                    yield ServerSentEvent(event="tool_start", data={"id": "quiz", "tool": "generate_quiz"})
                    result = await agent.create_quiz(uid, data.scope, data.message, data.quiz_count)
                    yield ServerSentEvent(event="tool_end", data={
                        "id": "quiz", "tool": "generate_quiz", "status": result.status,
                    })
                    payload = tool_payload(result)
                    if result.status == "error":
                        raise HTTPException(503, "出题失败，请检查检索和模型服务后重试")
                    if "quiz" in payload:
                        quizzes.append(payload["quiz"])
                    parts.append("测验已生成，可以开始答题。" if quizzes
                                 else payload.get("message", "当前资料不足，无法生成测验"))
                    yield ServerSentEvent(event="delta", data={"text": parts[0]})
                else:
                    async for name, payload in agent.run_agent(
                        uid, data.scope, history_for_model, data.message, sources, quizzes,
                    ):
                        yield ServerSentEvent(event=name, data=payload)

                    sources = unique_sources(sources)
                    if not await run_in_threadpool(retrieval.revisions_valid, uid, data.scope, sources):
                        raise HTTPException(409, "参考资料已变化，请重新提问")
                    yield ServerSentEvent(event="status", data={"message": "正在生成回答"})
                    next_validation = monotonic() + 0.35
                    async for token in agent.stream_answer(history_for_model, data.message, sources, quizzes):
                        if sources and monotonic() >= next_validation:
                            if not await run_in_threadpool(retrieval.revisions_valid, uid, data.scope, sources):
                                raise HTTPException(409, "参考资料已变化，请重新提问")
                            next_validation = monotonic() + 0.35
                        parts.append(token)
                        yield ServerSentEvent(event="delta", data={"text": token})

                if not parts:
                    raise HTTPException(502, "模型没有返回有效回答，请重试")
                if not await run_in_threadpool(retrieval.revisions_valid, uid, data.scope, sources):
                    raise HTTPException(409, "参考资料已变化，请重新提问")
                quiz = quizzes[0] if quizzes else None
                new_id = await run_in_threadpool(
                    complete_conversation, uid, conversation_id, version, history_for_model, data,
                    "".join(parts), sources, quiz["id"] if quiz else None,
                )
                if sources:
                    yield ServerSentEvent(event="sources", data={"items": [serialize_source(source) for source in sources]})
                if quiz:
                    yield ServerSentEvent(event="quiz", data=quiz)
                yield ServerSentEvent(event="done", data={"conversation_id": new_id})
        except HTTPException as exc:
            yield ServerSentEvent(event="error", data={"message": str(exc.detail), "status": exc.status_code})
        except (TimeoutError, ModelUnavailable):
            yield ServerSentEvent(event="error", data={"message": "模型调用超时或未配置，请重试"})
        except Exception as exc:
            logger.warning("Assistant run failed (%s)", type(exc).__name__)
            yield ServerSentEvent(event="error", data={"message": "模型或工具服务调用失败，请检查服务配置"})
    
    # 末尾才把events()产生的消息逐条交给fastAPi
    async for event in events():
        yield event


def get_owned_quiz(quiz_id: str, uid: int, db: Session) -> Quiz:
    row = db.scalar(select(Quiz).where(Quiz.id == quiz_id, Quiz.owner_id == uid))
    if row is None:
        raise HTTPException(404, "测验不存在")
    if not retrieval.revisions_valid(uid, Scope.model_validate(row.scope), row.sources):
        raise HTTPException(409, "测验的参考资料已变化，请重新生成")
    return row


# 读取当前用户的测验题目
@router.get("/quizzes/{quiz_id}")
def quiz_detail(quiz_id: str, user: User = Depends(security.get_current_user),
                db: Session = Depends(get_db)):
    return public_quiz(get_owned_quiz(quiz_id, user.uid, db))


# 接收测验答案并返回评分结果
@router.post("/quizzes/{quiz_id}/submit")
def score_quiz(quiz_id: str, data: QuizSubmit, user: User = Depends(security.get_current_user),
               db: Session = Depends(get_db)):
    row = get_owned_quiz(quiz_id, user.uid, db)
    if len(data.answers) != len(row.questions):
        raise HTTPException(422, "答案数量须与题目数量一致")
    results = []
    for answer, question in zip(data.answers, row.questions):
        source = row.sources[question["source_number"] - 1]
        results.append({
            "correct": answer == question["answer_index"],
            "answer_index": question["answer_index"],
            "explanation": question["explanation"],
            "source": serialize_source(source),
        })
    return {"score": sum(result["correct"] for result in results), "total": len(results), "results": results}


# 重建指定知识条目的向量索引
@router.post("/knowledge/{knowledge_id}/reindex")
# 兼容向量索引重建的旧地址
@compatibility_router.post("/knowledge/{knowledge_id}/reindex")
async def reindex(knowledge_id: int, user: User = Depends(security.get_current_user)):
    scope = Scope(knowledge_id=knowledge_id)
    try:
        with SessionLocal() as db:
            get_item(db, user, knowledge_id, owner=True)
        result = await call_tool((await load_tools(user.uid, scope))["reindex_knowledge"],
                                 {"knowledge_id": knowledge_id})
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(503, "索引服务暂不可用") from None
    if result.status == "error":
        raise HTTPException(503, "重建索引失败，请检查 Embedding 服务")
    return tool_payload(result)
