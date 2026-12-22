import io
import re
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from urllib.parse import urlparse

import httpx
import pandas as pd
from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile

from routers.schemas import ApiSyncRequest, Source, SourceSettings
from services.data_service import read_table

router = APIRouter(prefix='/api/data', tags=['数据管理'])
MAX_UPLOAD = 20 * 1024 * 1024


@router.get('/sources')
def sources(request: Request):
    return request.app.state.data.overview()


@router.get('/quality')
def quality(request: Request):
    return request.app.state.data.snapshot


@router.get('/imports')
def imports(request: Request):
    return request.app.state.store.read('state/imports.json', [])[::-1]


@router.post('/rebuild')
def rebuild(request: Request):
    return request.app.state.data.rebuild()


@router.post('/import')
def upload(request: Request, source: Source = Form(...), file: UploadFile = File(...)):
    content = file.file.read(MAX_UPLOAD + 1)
    if len(content) > MAX_UPLOAD:
        raise HTTPException(413, '文件不能超过20MB')
    try:
        frame = read_table(content, file.filename or 'upload.csv')
        return request.app.state.data.import_frame(source, frame, file.filename or 'upload.csv')
    except (pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeError, OSError) as exc:
        raise HTTPException(400, '文件无法读取，请检查文件格式和字段') from exc


@router.post('/sync/api')
async def sync_api(values: ApiSyncRequest, request: Request):
    parsed = urlparse(values.url)
    if parsed.scheme not in {'http', 'https'} or not parsed.hostname or parsed.username or parsed.password:
        raise HTTPException(400, '数据接口必须为有效的 HTTP/HTTPS URL，不能含用户名密码')
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            async with client.stream('GET', values.url) as response:
                response.raise_for_status()
                content = bytearray()
                async for chunk in response.aiter_bytes():
                    content.extend(chunk)
                    if len(content) > MAX_UPLOAD:
                        raise HTTPException(413, 'API 数据超过20MB')
        import json
        body = json.loads(content)
        records = body.get(values.records_key) if isinstance(body, dict) else body
        if not isinstance(records, list) or not records or not all(isinstance(x, dict) for x in records):
            raise ValueError('API 应返回非空 JSON 对象数组，或 records 字段')
        return request.app.state.data.import_frame(values.source, pd.DataFrame(records), 'api_sync.csv', 'api')
    except httpx.HTTPError as exc:
        raise HTTPException(502, '读取数据源 API 失败，请检查地址和服务状态') from exc


@router.post('/sync/sqlite')
def sync_sqlite(request: Request, source: Source = Form(...), table: str = Form(...), file: UploadFile = File(...)):
    if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{0,63}', table):
        raise HTTPException(400, '表名只能包含英文字母、数字和下划线')
    content = file.file.read(MAX_UPLOAD + 1)
    if len(content) > MAX_UPLOAD:
        raise HTTPException(413, '数据库文件不能超过20MB')
    try:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'input.db'
            path.write_bytes(content)
            with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as conn:
                frame = pd.read_sql_query(f'SELECT * FROM "{table}" LIMIT 100001', conn)
                if len(frame) > 100000:
                    raise ValueError('单次数据库同步最多100000行')
            return request.app.state.data.import_frame(source, frame, 'database_sync.csv', 'sqlite')
    except (sqlite3.Error, pd.errors.DatabaseError) as exc:
        raise HTTPException(400, '无法读取SQLite数据库或指定的数据表') from exc


@router.put('/sources/{source}')
def configure(source: Source, values: SourceSettings, request: Request):
    store = request.app.state.store
    with store.lock:
        settings = store.read('state/source_settings.json', {})
        old = dict(settings)
        settings[source] = values.model_dump()
        store.write('state/source_settings.json', settings)
        try:
            snapshot = request.app.state.data.rebuild()
        except Exception:
            store.write('state/source_settings.json', old)
            raise
        store.log('source_config', f'更新数据源 {source}')
    return {'source': source, **values.model_dump(), 'snapshot': snapshot}

