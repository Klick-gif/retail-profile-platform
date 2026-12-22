from fastapi import APIRouter, Request

from routers.schemas import ClusterRequest, RuleRequest

router = APIRouter(prefix='/api/segments', tags=['用户分群'])


@router.get('')
def list_segments(request: Request):
    return request.app.state.segments.list()


@router.post('/rules/preview')
def preview(values: RuleRequest, request: Request):
    return request.app.state.segments.rule(**values.model_dump(), persist=False)


@router.post('/rules')
def rule(values: RuleRequest, request: Request):
    return request.app.state.segments.rule(**values.model_dump())


@router.post('/cluster')
def cluster(values: ClusterRequest, request: Request):
    return request.app.state.segments.algorithm(**values.model_dump())


@router.get('/compare')
def compare(request: Request, ids: str):
    selected = [sid for sid in ids.split(',') if sid]
    if not 2 <= len(selected) <= 4:
        raise ValueError('请选择2至4个分群')
    return [{k: v for k, v in request.app.state.segments.get(sid).items() if k not in {'user_ids', 'model'}} for sid in selected]


@router.get('/{sid}')
def detail(sid: str, request: Request):
    return request.app.state.segments.get(sid)


@router.post('/{sid}/refresh')
def refresh(sid: str, request: Request):
    return request.app.state.segments.refresh(sid)

