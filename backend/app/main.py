"""Application factory. `create_app(settings)` is the entry point for servers and tests."""
from __future__ import annotations

import logging
import secrets
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from . import VERSION, briefing as briefing_api, documents as documents_api, events as events_api, jobs as jobs_api
from . import search as search_api, seed
from .body_limit import BodyLimit
from .config import Settings
from .db import Database
from .errors import ApiError
from .worker import WorkerPool

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s %(message)s')
logger = logging.getLogger('workstation')


def error_body(code: str, message: str) -> dict:
    return {'error': {'code': code, 'message': message}}


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    db = Database(settings.data_dir / 'workstation.sqlite3')
    db.migrate()
    events = events_api.EventLog(db)
    documents = documents_api.DocumentStore(db, settings.data_dir / 'documents', events)
    search = search_api.SearchService(db)
    jobs = jobs_api.JobStore(db, settings.data_dir / 'exports', documents, events)
    pool = WorkerPool(settings, documents, jobs, events)
    jobs.on_enqueue = pool.notify
    if settings.seed_demo:
        seed.install(db, documents, jobs, events)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        pool.start()
        events.record('system.started', 'system', f'工作站 {VERSION} 已启动', workers=pool.size)
        logger.info('workstation %s started with %s workers', VERSION, pool.size)
        try:
            yield
        finally:
            pool.stop()

    app = FastAPI(title='Document workstation', version=VERSION, lifespan=lifespan)
    app.state.settings, app.state.jobs, app.state.documents, app.state.pool = settings, jobs, documents, pool
    app.add_middleware(BodyLimit, max_bytes=1_000_000)

    @app.middleware('http')
    async def authorize(request: Request, call_next):
        supplied = request.headers.get('x-workbench-token', '').encode()
        if request.url.path.startswith('/api/') and not secrets.compare_digest(supplied, settings.token.encode()):
            return JSONResponse(error_body('forbidden', '无权访问工作站。'), status_code=403)
        return await call_next(request)

    @app.exception_handler(ApiError)
    async def api_error(request: Request, error: ApiError):
        return JSONResponse(error_body(error.code, error.message), status_code=error.status)

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, error: HTTPException):
        code = {404: 'not_found', 405: 'method_not_allowed'}.get(error.status_code, 'http_error')
        return JSONResponse(error_body(code, '请求的地址或方法不存在。'), status_code=error.status_code)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, error: RequestValidationError):
        fields = ['.'.join(str(part) for part in item['loc'][1:]) for item in error.errors()]
        body = error_body('invalid_request', '请求参数不合法：' + '、'.join(dict.fromkeys(fields)))
        return JSONResponse(body, status_code=422)

    @app.get('/health')
    def health():
        return {'status': 'ok'}

    api = APIRouter(prefix='/api')

    @api.get('/status')
    def status():
        counts = {state: 0 for state in jobs_api.STATES}
        for job in jobs.list():
            counts[job['state']] = counts.get(job['state'], 0) + 1
        return {'version': VERSION, 'documents': len(documents.all()), 'jobs': counts, 'workers': pool.size}

    api.include_router(documents_api.build_router(documents, events))
    api.include_router(search_api.build_router(search))
    api.include_router(jobs_api.build_router(jobs))
    api.include_router(events_api.build_router(events))
    api.include_router(briefing_api.build_router(settings.briefing_dir))
    app.include_router(api)
    return app
