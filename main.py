import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from config import ROOT, Settings
from routers import analysis_router, data_router, llm_router, marketing_router, profile_router, segment_router, system_router
from services.analysis_service import AnalysisService
from services.data_service import DataService
from services.llm_service import LLMService
from services.marketing_service import MarketingService
from services.profile_service import ProfileService
from services.report_service import ReportService
from services.segment_service import SegmentService
from services.storage import Store

logger = logging.getLogger('retail')


def create_app(settings=None):
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app):
        s = app.state
        s.settings = settings
        s.store = Store(settings.data_dir)
        s.data = DataService(settings, s.store)
        s.data.bootstrap()
        s.profiles = ProfileService(s.data)
        s.segments = SegmentService(s.data, s.store)
        s.marketing = MarketingService(s.data, s.segments, s.store)
        s.analysis = AnalysisService(s.marketing, s.store)
        s.llm = LLMService(settings, s.data, s.profiles, s.segments, s.marketing, s.analysis, s.store)
        s.reports = ReportService(s.data, s.profiles, s.segments, s.marketing, s.analysis, s.llm, s.store)
        logger.info('Ready: %s users, snapshot %s', len(s.data.profiles), s.data.snapshot['id'])
        yield

    app = FastAPI(title='新零售用户画像与精准营销分析平台', version='1.0.0', lifespan=lifespan,
                  description='多源数据接入、One-ID、画像、分群、营销、A/B效果评估与大模型流式分析。默认仅监听本机。')

    @app.exception_handler(ValueError)
    async def invalid(_request, exc):
        return JSONResponse({'detail': str(exc)}, status_code=400)

    @app.exception_handler(KeyError)
    async def missing(_request, exc):
        return JSONResponse({'detail': str(exc.args[0])}, status_code=404)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request, exc):
        if request.url.path in {'/api/system/llm', '/api/system/llm/test'}:
            details = [{'msg': error['msg']} for error in exc.errors()]
            return JSONResponse({'detail': details}, status_code=422)
        return await request_validation_exception_handler(request, exc)

    @app.middleware('http')
    async def timings(request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        response.headers['X-Process-Time-Ms'] = str(round((time.perf_counter()-start)*1000, 2))
        return response

    @app.get('/api/health', tags=['系统管理'])
    def health(request: Request):
        return {'status': 'ok', 'users': len(request.app.state.data.profiles), 'snapshot_id': request.app.state.data.snapshot['id']}

    for module in (data_router, profile_router, segment_router, marketing_router, analysis_router, llm_router, system_router):
        app.include_router(module.router)
    dist = ROOT / 'frontend' / 'dist'
    if (dist / 'assets').exists():
        app.mount('/assets', StaticFiles(directory=dist / 'assets'), name='assets')

    @app.get('/', include_in_schema=False)
    def index():
        if not (dist / 'index.html').exists():
            return JSONResponse({'message': '请先在 frontend 运行 npm install 和 npm run build，或启动 npm run dev', 'api_docs': '/docs'})
        return FileResponse(dist / 'index.html')

    return app


app = create_app()
