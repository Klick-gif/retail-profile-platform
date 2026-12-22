from fastapi import APIRouter, Query, Request

router = APIRouter(prefix='/api', tags=['用户画像'])


@router.get('/dashboard')
def dashboard(request: Request):
    return request.app.state.profiles.dashboard()


@router.get('/profiles')
def profiles(request: Request, search: str = '', lifecycle: str = '', value_group: str = '', city: str = '',
             page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=200), sort: str = 'monetary', descending: bool = True):
    return request.app.state.profiles.query(search, lifecycle, value_group, city, page, page_size, sort, descending)


@router.get('/profiles/compare')
def compare(request: Request, ids: str):
    selected = [uid for uid in ids.split(',') if uid]
    if not 2 <= len(selected) <= 4:
        raise ValueError('请选择2至4个用户进行对比')
    return [request.app.state.profiles.detail(uid) for uid in selected]


@router.get('/profiles/{uid}')
def detail(uid: str, request: Request):
    return request.app.state.profiles.detail(uid)


@router.get('/tags')
def tags(request: Request):
    return request.app.state.data.tags.definitions(request.app.state.data.profiles)


@router.get('/tags/{field}/distribution')
def distribution(field: str, request: Request):
    return request.app.state.profiles.distributions(field)

