"""Short-lived authenticated writing runs. Browser owns history and confirmed content."""
import asyncio
import logging
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from fastapi.sse import EventSourceResponse, ServerSentEvent

from app.ai.writing.agent import WritingError, run_writing
from app.config import settings
from app.models import User
from app.schemas.writing import WritingRequest
from app.security import get_current_user

router = APIRouter(prefix='/api/writing', tags=['写作助手'])
logger = logging.getLogger(__name__)
runs: dict[tuple[int, str], asyncio.Task] = {}


@router.post('/{task_id}/stop')
async def stop(task_id: str, user: User = Depends(get_current_user)):
    task = runs.get((user.uid, task_id))
    return {'stopped': task.cancel() if task and not task.cancelling() else False}


def prepare(data: WritingRequest, user: User = Depends(get_current_user)):
    if not settings.LLM_API_KEY or not settings.LLM_API_KEY.get_secret_value():
        raise HTTPException(503, '请在后端配置 LLM_API_KEY')
    if not data.message.strip():
        raise HTTPException(422, '请输入写作要求')
    return user.uid, data


@router.post('/stream', response_class=EventSourceResponse)
async def stream(run=Depends(prepare)):
    uid, data = run
    task_id = uuid4().hex
    events = asyncio.Queue()

    def emit(name, payload):
        events.put_nowait((name, payload))

    async def produce():
        try:
            async with asyncio.timeout(180):
                await run_writing(uid, task_id, data, emit)
            emit('task_done', {})
        except WritingError as exc:
            emit('task_error', {'message': str(exc)})
        except TimeoutError:
            emit('task_error', {'message': '本次请求超时，请缩小范围重试。'})
        except Exception as exc:
            logger.warning('Writing failed (%s)', type(exc).__name__)
            emit('task_error', {'message': '模型或写作服务调用失败，请检查服务配置后重试。'})

    key = (uid, task_id)
    task = asyncio.create_task(produce())
    # A stop can arrive even before produce has started.
    task.add_done_callback(lambda finished: emit('task_stopped', {}) if finished.cancelled() else None)
    runs[key] = task
    try:
        yield ServerSentEvent(event='task_start', data={'id': task_id, 'version': data.document.version})
        while True:
            name, payload = await events.get()
            yield ServerSentEvent(event=name, data=payload)
            if name in ('task_done', 'task_stopped', 'task_error'):
                break
    finally:
        runs.pop(key, None)
        if not task.done():
            task.cancel()
        await asyncio.gather(task, return_exceptions=True)
