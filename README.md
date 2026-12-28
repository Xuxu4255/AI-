# 智能知识库问答管理系统

## 本地启动

在 PowerShell 中从项目目录运行以下命令。Python 3.14 和 Node 24 已用于本地验证。

```powershell
cd backend
uv venv .venv --python 3.14
uv pip install --python .venv/Scripts/python.exe -r requirements.txt
```

首次配置时把 `.env.example` 复制为 `backend/.env`。已配置 `.env` 时，直接补充需要的变量。业务库使用 MySQL 8，当前本地库为 `knowledge_library_refactor`，字符集为 `utf8mb4`。运行时连接由 `DATABASE_URL` 指定。填写至少 32 字符的随机 `JWT_SECRET` 和自己的 `LLM_API_KEY`。默认模型为 `deepseek-flash`。

当前本地库已经初始化。要在另一台机器从空库初始化，先在 MySQL 创建独立数据库，用有建表权限的账号为当前终端设置 `DATABASE_URL`，从 `backend` 执行 `./.venv/Scripts/python.exe -m app.init_db`。清除该终端的环境变量后，服务会读取 `.env` 中的日常应用账号。日常账号只需目标库的查询和写入权限。

从 `backend` 分别在三个终端启动知识库 MCP、写作 MCP 和 API。

```powershell
.\.venv\Scripts\python.exe -m mcp_server.server
```

```powershell
.\.venv\Scripts\python.exe -m writing_mcp_server.server
```

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

在 `frontend` 启动前端：

```powershell
npm.cmd ci
npm.cmd run dev
```

打开 http://127.0.0.1:5173 ，注册账号后可以添加私有知识、检索资料、聊天和生成测验。API 文档位于 http://127.0.0.1:8000/docs 。

## 写作与预览

编辑器支持拖动调高、一键全屏和全屏使用 AI 助手。点击「插入表格」或「思维导图」即可填写内容，插入后自动进入分屏预览。示例和各格式的导出效果见 [v 1.02 更新说明](docs/更新说明-v1.02.md)。

点击写作页右上角的「AI 助手」打开侧栏。选中文字并发送要求，可在正文中检查修改建议。使用方法、数据流向和升级步骤见 [v 1.0 更新说明](docs/更新说明-v1.0.md)。

在「写作」中输入标题和正文，选择知识门类后即可保存到知识库。管理员可以在这里新建知识门类。文稿默认私有，选择「公开」后可发布到公共知识库。未提交的草稿按账号保存在当前浏览器中。

选中代码后点击「插入代码块」并选择语言，或直接粘贴带有 Markdown 围栏的代码。切换到「分屏」可边写边看，切换到「预览」或在知识库中点击标题可阅读并复制代码。

```python
def hello(name):
    print("你好", name)
```

HTML 导出包含语法高亮，DOCX 使用等宽字体和底纹，Markdown 和 TXT 保留原始代码围栏。未知语言按纯文本显示。

## 模型和索引配置

- 切换聊天模型时设置 `LLM_PROFILE=openai-compatible`，并填写该服务的 `LLM_BASE_URL`、`LLM_MODEL` 和 `LLM_API_KEY`。目标接口需要支持工具调用、流式 Chat Completions 和 JSON 对象输出。
- `EMBEDDING_PROVIDER=chroma` 使用 Chroma 内置模型，首次会下载模型权重。中文资料可配置 `local-http` 接入已有的 BGE Embedding 服务，或配置独立的 `openai-compatible` Embedding 接口。聊天模型与 Embedding 使用各自的地址和凭据。
- 有权限的资料在首次语义查询时生成索引。修改正文后会按新版本入索引。资料撤回、下架或删除后，查询按 SQL 的当前权限范围过滤。向量文件默认保存在 `backend/.chroma`。
- FastMCP 默认只监听回环地址，内部签名由 `MCP_SIGNING_SECRET` 或 `JWT_SECRET` 派生。三个 Python 进程读取同一份配置。写作 MCP 默认使用 `WRITING_MCP_PORT=8002`，不查询业务库或向量库。

## 验证

从 `backend` 运行 `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`。测试使用独立的 FastMCP、SQLite 和 Chroma，聊天及 Embedding 使用本地模拟接口。从 `frontend` 运行 `node --test tests/*.test.js` 检查代码块、导出和修改建议，运行 `npm.cmd run build` 检查生产构建。
