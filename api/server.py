import logging
import traceback
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from core.graph_builder import WorkflowManager
from core.config import settings
from models.schemas import ErrorResponse
from .routes import router
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info('🚀 正在启动 GeoAgent-Pro 引擎...')
    try:
        workflow_manager = WorkflowManager()
        app.state.workflow_manager = workflow_manager
        logger.info('✔️ 多智能体工作流引擎加载完毕！')
    except Exception as e:
        logger.error(f'❌ 引擎加载失败: {e}')
        raise e
    yield
    logger.info('🛑 正在关闭服务器，清理沙盒缓存...')
    app.state.workflow_manager = None
app = FastAPI(title='GeoAgent-Pro API', description='解析几何智能出题与图文对齐系统 (基于 Neuro-Symbolic & Multi-Agent)', version='1.0.0', lifespan=lifespan, debug=settings.DEBUG_MODE)
app.add_middleware(CORSMiddleware, allow_origins=['*'], allow_credentials=True, allow_methods=['*'], allow_headers=['*'])

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f'服务器内部异常: {str(exc)}\n{traceback.format_exc()}')
    error_resp = ErrorResponse(status='error', error_message=f'服务器内部错误: {str(exc)}', error_code=500, trace_id=request.headers.get('X-Request-ID', 'unknown'))
    return JSONResponse(status_code=500, content=error_resp.model_dump())
app.include_router(router, prefix='/api/v1')

@app.get('/', tags=['System'])
async def root():
    return {'message': 'Welcome to GeoAgent-Pro API. Visit /docs for Swagger UI.'}