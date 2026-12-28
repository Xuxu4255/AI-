from fastapi import FastAPI

from app import APP_NAME
from app.api import ai, auth, categories, knowledge, search, spaces, writing

#新建一个FASTAPI实例
app = FastAPI(title=APP_NAME)

#把认证模块的路由接入前缀加上/api
app.include_router(auth.router, prefix="/api")

# 注册公共分类的查询和管理接口（/api/categories），文档分组为「公共分类」。
app.include_router(categories.router, prefix="/api", tags=["公共分类"])

# 注册公有知识的关键词搜索接口（/api/search/knowledge），文档分组为「关键词搜索」。
app.include_router(search.router, prefix="/api", tags=["关键词搜索"])

# 注册知识条目、书架、个人分类和管理接口。路由组已自带 /api 前缀。
app.include_router(spaces.router)

# 注册知识助手的会话、流式聊天、搜索和测验接口。路由组已自带 /api/ai 前缀。
app.include_router(ai.router)
app.include_router(writing.router)

# 保留旧的向量索引重建地址 /api/knowledge/{knowledge_id}/reindex，路由组已设为在文档中隐藏。
app.include_router(ai.compatibility_router)


# 保留旧的认证和用户地址，例如 /auth/login。include_in_schema=False 只从接口文档中隐藏这些路由，接口仍可访问。
app.include_router(auth.router, include_in_schema=False)

# 保留旧的公共分类地址 /categories，并在接口文档中隐藏。
app.include_router(categories.router, include_in_schema=False)

# 保留旧的关键词搜索地址 /search/knowledge，并在接口文档中隐藏。
app.include_router(search.router, include_in_schema=False)

# 保留旧的知识接口，例如 /knowledge 和 /knowledge/{knowledge_kid}，并在接口文档中隐藏。
app.include_router(knowledge.router, include_in_schema=False)



# 返回 API 名称，便于从根路径确认后端可访问
@app.get("/")
def root():
    return {"message": f"{APP_NAME} API"}

# 返回健康检查状态，确认后端能响应请求
@app.get("/api/health")
def health():
    return {"status": "ok"}
