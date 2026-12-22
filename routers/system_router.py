from fastapi import APIRouter, HTTPException, Request

from engines.llm_client import LLMError
from routers.schemas import LLMConnectionSettings, SystemSettings

router = APIRouter(prefix='/api/system', tags=['系统管理'])


@router.get('/settings')
def settings(request: Request):
    state = request.app.state
    return {'reference_date': state.store.read('state/settings.json', {}).get('reference_date', state.settings.reference_date),
            'resolved_reference_date': state.data.snapshot['reference_date'], 'llm': state.llm.client.status(),
            'storage': '本地 JSON/CSV 与 TF-IDF 向量索引', 'delivery_mode': '本地出站队列', 'version': '1.0.0'}


@router.put('/settings')
def configure(values: SystemSettings, request: Request):
    state = request.app.state
    with state.store.lock:
        old = state.store.read('state/settings.json', {})
        state.store.write('state/settings.json', {'reference_date': values.reference_date.isoformat() if values.reference_date else ''})
        try:
            state.data.rebuild()
        except Exception:
            state.store.write('state/settings.json', old)
            raise
    return settings(request)


@router.get('/logs')
def logs(request: Request):
    return request.app.state.store.read('state/logs.json', [])[-100:][::-1]


@router.put('/llm')
def configure_llm(values: LLMConnectionSettings, request: Request):
    return request.app.state.llm.configure(values.model_dump())


@router.post('/llm/test')
async def test_llm_connection(values: LLMConnectionSettings, request: Request):
    try:
        return await request.app.state.llm.test_connection(values.model_dump())
    except LLMError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

