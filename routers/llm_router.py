import json

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from routers.schemas import ChatRequest

router = APIRouter(prefix='/api/llm', tags=['智能分析'])


@router.get('/status')
def status(request: Request):
    return request.app.state.llm.client.status()


@router.get('/history')
def history(request: Request):
    return request.app.state.store.read('state/conversations.json', [])[-30:][::-1]


@router.post('/chat')
async def chat(values: ChatRequest, request: Request):
    if values.segment_id:
        request.app.state.segments.get(values.segment_id)
    async def generate():
        async for event in request.app.state.llm.stream(**values.model_dump()):
            yield 'data: ' + json.dumps(event, ensure_ascii=False) + '\n\n'
    return StreamingResponse(generate(), media_type='text/event-stream', headers={'Cache-Control': 'no-cache', 'X-Accel-Buffering': 'no'})

