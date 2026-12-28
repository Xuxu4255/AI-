import hashlib
import math
import threading
from functools import lru_cache

import chromadb
import httpx
from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
from fastapi import HTTPException
from langchain_openai import OpenAIEmbeddings

from app.config import settings
from app.database import SessionLocal
from app.models import Knowledge, User
from app.schemas.ai import Scope
from app.services import spaces

# 切片，每片取多少字符
CHUNK_SIZE = 440

# 每次把切片起点往后移多少个字
CHUNK_STRIDE = 340

index_lock = threading.RLock()


# 用知识 ID、标题和正文生成索引版本标识。
def index_key(item: Knowledge) -> str:
    contents = f"{item.kid}\n{item.title}\n{item.content}"
    return hashlib.sha256(contents.encode()).hexdigest()


# 按用户权限、空间、分类和知识 ID 构建查询。
def scoped_query(db, user: User, scope: Scope):
    query = spaces.scoped(db, user, scope.space, scope.category_id)
    if scope.knowledge_id is not None:
        query = query.filter(Knowledge.kid == scope.knowledge_id)
    return query


# 按 ID 获取用户，用户不存在时返回 401 错误。
def require_user(db, uid: int) -> User:
    user = db.get(User, uid)
    if user is None:
        raise HTTPException(401, "用户不存在")
    return user


# 组装引用记录，包含正文片段、起始位置、版本和出处。
def source_record(item: Knowledge, excerpt: str, position: int) -> dict:
    return {
        "knowledge_id": item.kid,
        "title": item.title,
        "excerpt": excerpt,
        "position": position,
        "revision": index_key(item),
        "origins": [
            {"name": doc.source_name, "url": doc.source_url}
            for doc in item.documents if doc.source_name or doc.source_url
        ],
    }


# 检查所有引用的知识仍可访问，且标题和正文版本未变化。
def revisions_valid(uid: int, scope: Scope, sources: list[dict]) -> bool:
    if not sources:
        return True
    with SessionLocal() as db:
        user = require_user(db, uid)
        ids = {source["knowledge_id"] for source in sources}
        records = scoped_query(db, user, scope).filter(Knowledge.kid.in_(ids)).all()
        revisions = {item.kid: index_key(item) for item in records}
        return all(revisions.get(source["knowledge_id"]) == source["revision"] for source in sources)


# 按 ID 读取可访问的知识，返回正文开头最多 4800 个字符的分段引用。
def lookup(uid: int, scope: Scope, knowledge_id: int) -> list[dict]:
    with SessionLocal() as db:
        item = scoped_query(db, require_user(db, uid), scope).filter(Knowledge.kid == knowledge_id).first()
        if item is None:
            raise HTTPException(404, "知识不存在或不可访问")
        return [source_record(item, item.content[pos:pos + 1200], pos)
                for pos in range(0, min(len(item.content), 4800), 1200)]


# 创建并缓存 OpenAI 兼容客户端或 Chroma 默认嵌入函数。
@lru_cache
def embedding_client():
    if settings.EMBEDDING_PROVIDER == "openai-compatible":
        if not (settings.EMBEDDING_BASE_URL and settings.EMBEDDING_MODEL and settings.EMBEDDING_API_KEY):
            raise RuntimeError("请配置独立的 Embedding 地址、模型和密钥")
        return OpenAIEmbeddings(
            model=settings.EMBEDDING_MODEL,
            base_url=settings.EMBEDDING_BASE_URL,
            api_key=settings.EMBEDDING_API_KEY,
            check_embedding_ctx_length=False,
            request_timeout=30,
            max_retries=0,
        )
    return DefaultEmbeddingFunction()


# 生成查询或文档向量，并检查向量数量、维度和数值。
def embed(texts: list[str], mode: str) -> list:
    match settings.EMBEDDING_PROVIDER:
        case "local-http":
            url = (settings.EMBEDDING_BASE_URL or "http://127.0.0.1:8011").rstrip("/")
            output = []
            expected = settings.EMBEDDING_MODEL or "BAAI/bge-small-zh-v1.5"
            with httpx.Client(timeout=30) as client:
                for start in range(0, len(texts), 8):
                    response = client.post(
                        f"{url}/embeddings", json={"texts": texts[start:start + 8], "text_type": mode},
                    )
                    response.raise_for_status()
                    data = response.json()
                    actual = data["model"]
                    if actual != expected and not actual.startswith(expected + "@"):
                        raise RuntimeError("本地 Embedding 模型与配置不符")
                    output.extend(data["vectors"])
        case "openai-compatible":
            model = embedding_client()
            output = [model.embed_query(texts[0])] if mode == "query" else model.embed_documents(texts)
        case _:
            model = embedding_client()
            output = model.embed_query(texts) if mode == "query" else model(texts)

    vectors = [[float(value) for value in vector] for vector in output]
    if len(vectors) != len(texts) or any(
        not vector or len(vector) != len(vectors[0]) or not all(math.isfinite(value) for value in vector)
        for vector in vectors
    ):
        raise RuntimeError("Embedding 服务返回了无效向量")
    return vectors


# 根据数据库、嵌入模型和切分配置获取或创建 Chroma 集合。
@lru_cache
def collection():
    identity = (
        settings.DATABASE_URL, settings.EMBEDDING_PROVIDER,
        settings.EMBEDDING_BASE_URL, settings.EMBEDDING_MODEL, CHUNK_SIZE, CHUNK_STRIDE,
    )
    name = "knowledge-" + hashlib.sha256(repr(identity).encode()).hexdigest()[:20]
    client = chromadb.PersistentClient(path=str(settings.CHROMA_PATH))
    return client.get_or_create_collection(
        name=name,
        configuration={"hnsw": {"space": "cosine"}},
        embedding_function=None,
    )


# 为缺少索引的知识版本补建向量索引，并返回版本与知识条目的映射。
def ensure_index(items: list[Knowledge]) -> dict[str, Knowledge]:
    records = {index_key(item): item for item in items}
    revisions = list(records)
    index = collection()
    with index_lock:
        for start in range(0, len(revisions), 48):
            keys = revisions[start:start + 48]
            # 用起点为 0 的片段判断这个版本是否已经建过索引。
            existing = index.get(ids=[f"{key}:0" for key in keys], include=[])["ids"]
            indexed = set(existing)
            ids, texts, metadata = [], [], []
            for key in keys:
                if f"{key}:0" in indexed:
                    continue
                item = records[key]
                # 按固定步长切正文，将标题和片段一起用于生成向量。
                for pos in range(0, max(1, len(item.content)), CHUNK_STRIDE):
                    excerpt = item.content[pos:pos + CHUNK_SIZE]
                    ids.append(f"{key}:{pos}")
                    texts.append(f"{item.title}\n{excerpt}")
                    metadata.append({"revision": key, "knowledge_id": item.kid, "position": pos})
            # 每批最多写入 48 个片段，从后往前写，让首片段最后一批入库。
            for end in range(len(ids), 0, -48):
                offset = max(0, end - 48)
                index.upsert(
                    ids=ids[offset:end], embeddings=embed(texts[offset:end], "document"),
                    metadatas=metadata[offset:end],
                )
    return records


# 在用户有权访问的知识范围内执行关键词或语义检索。
def search(uid: int, scope: Scope, query: str, limit: int = 5, mode: str = "semantic") -> list[dict]:
    with SessionLocal() as db:
        permitted = scoped_query(db, require_user(db, uid), scope)
        if mode == "keyword":
            # 在 MySQL 中匹配标题或正文，再截取命中位置附近的文字。
            query_text = query.strip()
            rows = permitted.filter(
                Knowledge.title.contains(query_text, autoescape=True)
                | Knowledge.content.contains(query_text, autoescape=True)
            ).order_by(Knowledge.kid.desc()).limit(limit)
            sources = []
            for item in rows:
                match = item.content.casefold().find(query_text.casefold())
                position = max(0, match - 100)
                sources.append(source_record(item, item.content[position:position + CHUNK_SIZE], position))
            return sources

        items = permitted.all()
        if not items:
            return []
        # 补齐向量索引，仅在本次查询可访问的知识版本中查找相近片段。
        records = ensure_index(items)
        result = collection().query(
            query_embeddings=embed([query], "query"), n_results=limit,
            where={"revision": {"$in": list(records)}},
            include=["metadatas", "distances"],
        )
        sources = []
        # 根据命中片段的位置从原正文截取引用，并附上相似度分数。
        for meta, distance in zip(result["metadatas"][0], result["distances"][0]):
            item = records[meta["revision"]]
            pos = meta["position"]
            source = source_record(item, item.content[pos:pos + CHUNK_SIZE], pos)
            source["score"] = round(1 - distance, 4)
            sources.append(source)
        return sources


# 校验条目归属后，删除旧向量并重建指定知识的索引。
def reindex(uid: int, scope: Scope, knowledge_id: int) -> int:
    with SessionLocal() as db:
        user = require_user(db, uid)
        item = scoped_query(db, user, scope).filter(Knowledge.kid == knowledge_id).first()
        if item is None or item.created_by != uid:
            raise HTTPException(404, "知识不存在或不可重建索引")
        with index_lock:
            collection().delete(where={"knowledge_id": knowledge_id})
            ensure_index([item])
        return knowledge_id
