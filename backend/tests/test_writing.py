"""Local model fixture, authenticated API and separate loopback Writing MCP."""
import json
import os
import secrets
import subprocess
import sys
import threading
import time
import unittest
from contextlib import ExitStack
from http.server import ThreadingHTTPServer

import httpx
from pydantic import ValidationError

from app.schemas.writing import Edit, Snapshot
from writing_mcp_server.document import propose, structure
from test_assistant import Provider, available_port, ready, read_events, stop, temporary_storage


class Writer(Provider):
    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        context = json.loads(data['messages'][-1]['content'])
        if data.get('response_format'):
            if not context['materials']:
                plan = {'action': 'read', 'reads': [{'tool': 'get_selection'}]}
            else:
                plan = {'action': 'edit', 'edits': [
                    {'operation': 'replace', 'target': 'selection', 'instruction': '润色'},
                    {'operation': 'append', 'instruction': '续写'},
                ]}
            self.send_json({'id': 'test', 'model': 'test', 'object': 'chat.completion', 'created': 1,
                            'choices': [{'index': 0, 'finish_reason': 'stop', 'message': {
                                'role': 'assistant', 'content': json.dumps(plan)}}]})
            return
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.end_headers()
        for text in ('修改', '完成'):
            chunk = {'id': 'test', 'model': 'test', 'object': 'chat.completion.chunk', 'created': 1,
                     'choices': [{'index': 0, 'delta': {'content': text}, 'finish_reason': None}]}
            self.wfile.write(b'data: ' + json.dumps(chunk).encode() + b'\n\n')
            self.wfile.flush()
            if context['request'] == 'stop':
                time.sleep(2)
        self.wfile.write(b'data: [DONE]\n\n')


class WritingTests(unittest.TestCase):
    def test_positions(self):
        doc = Snapshot(title='文稿', content='😀甲乙甲', start=2, end=3, version=4)
        self.assertEqual(propose(doc, [Edit(operation='replace')])['edits'][0]['original'], '甲')
        self.assertEqual(propose(doc, [Edit(operation='append')])['edits'][0]['start'], 5)
        with self.assertRaises(ValidationError):
            Snapshot(content='😀', start=1, end=1, version=0)
        with self.assertRaises(ValueError):
            propose(doc, [Edit(operation='delete', target='match', match='甲')])
        with self.assertRaises(ValueError):
            propose(doc, [Edit(operation='delete'), Edit(operation='replace', target='document')])
        headings, blocks = structure('# A\n~~~python\n# comment\n~~~\n## B')
        self.assertEqual([h['title'] for h in headings], ['A', 'B'])
        self.assertEqual(len(blocks), 1)

    def test_stream(self):
        with temporary_storage() as root, ExitStack() as stack:
            provider = ThreadingHTTPServer(('127.0.0.1', 0), Writer)
            threading.Thread(target=provider.serve_forever, daemon=True).start()
            stack.callback(provider.server_close)
            stack.callback(provider.shutdown)
            port = available_port()
            mcp_port = available_port()
            base = f'http://127.0.0.1:{port}'
            env = dict(os.environ, DATABASE_URL='sqlite:///' + (root / 'writing.db').as_posix(),
                       JWT_SECRET=secrets.token_urlsafe(40), MCP_SIGNING_SECRET=secrets.token_urlsafe(40),
                       WRITING_MCP_PORT=str(mcp_port), LLM_API_KEY='mock', LLM_PROFILE='openai-compatible',
                       LLM_BASE_URL=f'http://127.0.0.1:{provider.server_port}/v1', CHROMA_PATH=str(root / 'vectors'))
            subprocess.run([sys.executable, '-m', 'app.init_db'], env=env, check=True)
            mcp = subprocess.Popen([sys.executable, '-m', 'writing_mcp_server.server'], env=env)
            stack.callback(stop, mcp)
            api = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'app.main:app', '--port', str(port),
                                    '--log-level', 'warning'], env=env)
            stack.callback(stop, api)
            ready(mcp, f'http://127.0.0.1:{mcp_port}/mcp', lambda r: r.status_code in (405, 400, 406))
            ready(api, base + '/api/health', lambda r: r.is_success)
            client = stack.enter_context(httpx.Client(base_url=base, timeout=30))
            credentials = {'username': 'writer', 'password': 'sample-password'}
            client.post('/api/register', json={**credentials, 'email': 'writer@example.com'}).raise_for_status()
            body = dict(message='编辑', mode='auto',
                        document=dict(content='😀原文。', start=2, end=4, version=1))
            path = '/api/writing/stream'
            self.assertEqual(client.post(path, json=body).status_code, 401)
            token = client.post('/api/auth/login', json=credentials).json()['access_token']
            client.headers['Authorization'] = 'Bearer ' + token

            def run(**fields):
                response = client.post(path, json={**body, **fields})
                response.raise_for_status()
                events = read_events(response)
                self.assertEqual(events[-1][0], 'task_done', events)
                return events

            events = run()
            edits = [d for name, d in events if name == 'edit_start']
            self.assertEqual([(e['start'], e['end']) for e in edits], [(2, 4), (5, 5)])
            self.assertEqual(sum(name == 'edit_delta' for name, _ in events), 4)
            self.assertIn('propose_batch_edits', [d['tool'] for n, d in events if n == 'tool_start'])
            chat = run(mode='chat')
            self.assertTrue(any(name == 'message_delta' for name, _ in chat))
            self.assertFalse(any(name.startswith('edit') for name, _ in chat))
            with client.stream('POST', path, json={**body, 'message': 'stop'}) as response:
                for line in response.iter_lines():
                    if line.startswith('event:'):
                        kind = line[6:].strip()
                        if kind == 'task_stopped':
                            break
                    if line.startswith('data:') and kind == 'task_start':
                        task = json.loads(line[5:])['id']
                    if line.startswith('data:') and kind == 'edit_delta':
                        self.assertTrue(client.post(f'/api/writing/{task}/stop').json()['stopped'])
                self.assertEqual(kind, 'task_stopped')
