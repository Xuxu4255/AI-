"""End-to-end exercise with real SQLite, Chroma, and FastMCP processes.

The external chat and embeddings endpoints are deterministic local fixtures.
Run from backend with: python -m unittest discover -s tests -v
"""

import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time
import unittest
from contextlib import ExitStack, contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import mkdtemp

import httpx


class Provider(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def send_json(self, payload):
        body = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/embeddings":
            vectors = [[1, 1 if "柠檬" in text else 0, 0.25] for text in payload["texts"]]
            self.send_json({"model": "smoke-embedding", "vectors": vectors})
            return

        if self.path != "/v1/chat/completions":
            self.send_error(404)
            return
        messages = payload["messages"]
        model = payload["model"]
        message = {"role": "assistant", "content": "准备完成"}
        reason = "stop"
        if payload.get("tools"):
            tool_results = [entry for entry in messages if entry["role"] == "tool"]
            prompt = [entry["content"] for entry in messages if entry["role"] == "user"][-1]
            if "你好" not in prompt and (not tool_results or ("两次" in prompt and len(tool_results) == 1)):
                assert messages[0]["role"] == "system"
                if "请出题" in prompt:
                    function = {"name": "generate_quiz", "arguments": '{"topic":"柠檬","count":1}'}
                else:
                    function = {"name": "search_materials", "arguments": '{"query":"柠檬"}'}
                message = {"role": "assistant", "content": None, "tool_calls": [{
                    "id": f"call_{len(tool_results)}",
                    "type": "function",
                    "function": function,
                }]}
                reason = "tool_calls"
        elif payload.get("response_format"):
            message["content"] = json.dumps({
                "title": "资料测验",
                "questions": [{
                    "prompt": "哪一种水果？",
                    "options": ["柠檬", "苹果", "西瓜", "蓝莓"],
                    "answer_index": 0,
                    "explanation": "原文记载了柠檬。",
                    "source_number": 1,
                }],
            }, ensure_ascii=False)
        elif payload.get("stream"):
            final_input = json.loads(messages[-1]["content"])
            text = ("柠檬资料 [1]", "可以开始学习。") if final_input["evidence"] else ("你好。", "有什么可以帮你？")
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            for content in text:
                chunk = {
                    "id": "chat-smoke", "object": "chat.completion.chunk", "created": 1, "model": model,
                    "choices": [{"index": 0, "delta": {"content": content}, "finish_reason": None}],
                }
                self.wfile.write(b"data: " + json.dumps(chunk).encode() + b"\n\n")
                self.wfile.flush()
            self.wfile.write(b"data: [DONE]\n\n")
            return
        self.send_json({
            "id": "chat-smoke", "object": "chat.completion", "created": 1, "model": model,
            "choices": [{"index": 0, "message": message, "finish_reason": reason}],
        })


def available_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def stop(process):
    process.terminate()
    process.wait(timeout=8)


@contextmanager
def temporary_storage():
    directory = Path(mkdtemp(prefix="knowledge-smoke-")).resolve()
    try:
        yield directory
    finally:
        # Windows may release the native Chroma index handles shortly after process exit.
        for attempt in range(20):
            try:
                shutil.rmtree(directory)
                break
            except PermissionError:
                if attempt == 19:
                    raise
                time.sleep(0.15)


def ready(process, url, predicate):
    with httpx.Client(timeout=1) as client:
        for _ in range(100):
            if process.poll() is not None:
                raise RuntimeError(f"Process stopped: {process.args}")
            try:
                if predicate(client.get(url)):
                    return
            except httpx.TransportError:
                pass
            time.sleep(0.2)
    raise RuntimeError(f"Startup timed out: {url}")


def read_events(response):
    kind = ""
    events = []
    for line in response.iter_lines():
        if line.startswith("event: "):
            kind = line[7:]
        elif line.startswith("data: "):
            events.append((kind, json.loads(line[6:])))
    return events


class AssistantTest(unittest.TestCase):
    def test_end_to_end(self):
        provider = ThreadingHTTPServer(("127.0.0.1", 0), Provider)
        thread = threading.Thread(target=provider.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(provider.server_close)
        self.addCleanup(provider.shutdown)
        base = f"http://127.0.0.1:{provider.server_port}"

        with temporary_storage() as root, ExitStack() as stack:
            mcp_port, api_port = available_port(), available_port()
            mcp_url = f"http://127.0.0.1:{mcp_port}/mcp"
            api_url = f"http://127.0.0.1:{api_port}"
            env = {
                **os.environ,
                "DATABASE_URL": f"sqlite:///{(root / 'test.db').as_posix()}",
                "JWT_SECRET": secrets.token_urlsafe(40),
                "MCP_SIGNING_SECRET": secrets.token_urlsafe(40),
                "MCP_URL": mcp_url,
                "MCP_PORT": str(mcp_port),
                "MCP_HOST": "127.0.0.1",
                "LLM_PROFILE": "openai-compatible",
                "LLM_MODEL": "smoke-chat",
                "LLM_BASE_URL": base + "/v1",
                "LLM_API_KEY": "smoke",
                "EMBEDDING_PROVIDER": "local-http",
                "EMBEDDING_BASE_URL": base,
                "EMBEDDING_MODEL": "smoke-embedding",
                "CHROMA_PATH": str(root / "vectors"),
                "PYTHONIOENCODING": "utf-8",
            }
            subprocess.run([sys.executable, "-m", "app.init_db"], env=env, check=True)
            mcp = subprocess.Popen([sys.executable, "-m", "mcp_server.server"], env=env)
            stack.callback(stop, mcp)
            api = subprocess.Popen(
                [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(api_port),
                 "--log-level", "warning"], env=env,
            )
            stack.callback(stop, api)
            ready(mcp, mcp_url, lambda response: response.status_code in {400, 405, 406})
            ready(api, api_url + "/api/health", lambda response: response.is_success)
            client = stack.enter_context(httpx.Client(base_url=api_url, timeout=40))
            app_name = "智能知识库问答管理系统"
            self.assertEqual(client.get("/openapi.json").json()["info"]["title"], app_name)
            self.assertEqual(client.get("/").json()["message"], f"{app_name} API")

            def call(method, path, status=200, body=None, headers=None):
                response = client.request(method, path, json=body, headers=headers)
                self.assertEqual(response.status_code, status, response.text)
                return response.json()

            def login(name):
                login_body = {"username": name, "password": "sample-password"}
                call("POST", "/api/register", 201, {**login_body, "email": f"{name}@example.com"})
                data = call("POST", "/api/auth/login", body=login_body)
                return {"Authorization": "Bearer " + data["access_token"]}

            def chat(payload, headers):
                with client.stream("POST", "/api/ai/chat/stream", json=payload, headers=headers) as response:
                    self.assertEqual(response.status_code, 200)
                    self.assertIn("text/event-stream", response.headers["content-type"])
                    events = read_events(response)
                self.assertEqual(events[-1][0], "done", events)
                return events

            a, b = login("alice"), login("bob")
            category = call("GET", "/api/categories", headers=a)["items"][0]["cid"]
            personal = call("POST", "/api/personal/categories", 201, {"name": "笔记"}, a)["id"]
            note = call("POST", "/api/knowledge", 201, {
                "title": "柠檬笔记", "content": "柠檬是一种柑橘类水果。", "personal_category_id": personal,
                "category_id": category,
            }, a)["knowledge"]
            kid = note["kid"]
            query = {"query": "柠檬"}
            self.assertEqual(call("POST", "/api/ai/search", body=query, headers=b)["sources"], [])
            found = call("POST", "/api/ai/search", body=query, headers=a)["sources"]
            self.assertEqual(found[0]["knowledge_id"], kid)
            self.assertIn("柠檬", found[0]["excerpt"])
            self.assertEqual(call("POST", "/api/ai/search", body={
                **query, "scope": {"knowledge_id": kid},
            }, headers=b)["sources"], [])
            call("POST", f"/api/knowledge/{kid}/reindex", headers=a)
            call("POST", f"/api/knowledge/{kid}/reindex", 404, headers=b)

            command = """
import asyncio, os
from langchain_mcp_adapters.client import MultiServerMCPClient
from app.ai.mcp_client import call_tool, load_tools
from app.schemas.ai import Scope
async def verify():
    client = MultiServerMCPClient({'library': {'transport': 'streamable_http', 'url': os.environ['MCP_URL']}})
    tools = {tool.name: tool for tool in await client.get_tools()}
    result = await call_tool(tools['get_knowledge'], {'knowledge_id': 1})
    assert result.status == 'error'
    tools = await load_tools(2, Scope())
    result = await call_tool(tools['get_knowledge'], {'knowledge_id': 1})
    assert result.status == 'error'
asyncio.run(verify())
"""
            subprocess.run([sys.executable, "-c", command], env=env, check=True)

            for prompt, expected_calls in [("你好", 0), ("柠檬是什么？", 1), ("检索柠檬两次", 2)]:
                events = chat({"message": prompt}, a)
                self.assertEqual(sum(name == "tool_start" for name, _ in events), expected_calls)
                self.assertGreaterEqual(sum(name == "delta" for name, _ in events), 2)
            conversation = events[-1][1]["conversation_id"]
            call("GET", f"/api/ai/conversations/{conversation}", 404, headers=b)
            call("GET", f"/api/ai/conversations/{conversation}", headers=a)
            call("POST", "/api/ai/chat/stream", 404,
                 {"message": "续问", "conversation_id": conversation}, b)

            quiz_events = chat({"message": "柠檬", "mode": "quiz", "quiz_count": 1}, a)
            quiz = next(payload for name, payload in quiz_events if name == "quiz")
            self.assertNotIn("answer_index", quiz["questions"][0])
            self.assertNotIn("explanation", quiz["questions"][0])
            quiz_path = "/api/ai/quizzes/" + quiz["id"]
            call("GET", quiz_path, 404, headers=b)
            self.assertEqual(call("POST", quiz_path + "/submit", body={"answers": [0]}, headers=a)["score"], 1)
            prompted = chat({"message": "柠檬，请出题"}, a)
            self.assertTrue(any(name == "quiz" for name, _ in prompted))
            call("PATCH", f"/api/knowledge/{kid}/visibility", body={"visibility": "public"}, headers=a)
            public = {**query, "scope": {"space": "public"}}
            self.assertTrue(call("POST", "/api/ai/search", body=public, headers=b)["sources"])
            selected = {
                "message": "你好，这个知识点怎么理解更加简单",
                "scope": {"space": "public", "knowledge_id": kid},
            }
            selected_events = chat(selected, b)
            self.assertEqual(
                [payload["tool"] for name, payload in selected_events if name == "tool_start"],
                ["get_knowledge"],
            )
            selected_sources = next(payload["items"] for name, payload in selected_events if name == "sources")
            self.assertEqual([source["knowledge_id"] for source in selected_sources], [kid])
            self.assertIn("柠檬是一种柑橘类水果", selected_sources[0]["excerpt"])
            self.assertIn("柠檬资料 [1]", "".join(
                payload["text"] for name, payload in selected_events if name == "delta"
            ))
            call("PATCH", f"/api/knowledge/{kid}/visibility", body={"visibility": "private"}, headers=a)
            self.assertEqual(call("POST", "/api/ai/search", body=public, headers=b)["sources"], [])
            with client.stream("POST", "/api/ai/chat/stream", json=selected, headers=b) as response:
                self.assertEqual(response.status_code, 200)
                denied_events = read_events(response)
            self.assertEqual(denied_events[-1][0], "error")
            self.assertEqual(denied_events[-1][1]["status"], 404)
            self.assertFalse(any(name in {"delta", "sources", "done"} for name, _ in denied_events))
            call("PUT", f"/api/knowledge/{kid}", body={
                "title": "已更新", "content": "替换后的知识原文。", "personal_category_id": personal,
                "category_id": category,
            }, headers=a)
            call("GET", quiz_path, 409, headers=a)
            self.assertFalse(call("GET", f"/api/ai/conversations/{conversation}", headers=a)["messages"])
            call("POST", "/api/logout", headers=b)
            call("GET", "/api/ai/conversations", 401, headers=b)
