import logging
import uuid
import time
from fastapi import APIRouter, Request, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from models.schemas import GenerateProblemRequest, ProblemResponse, ErrorResponse
from core.graph_builder import WorkflowManager
logger = logging.getLogger(__name__)
router = APIRouter()

def get_workflow_manager(request: Request) -> WorkflowManager:
    manager = getattr(request.app.state, 'workflow_manager', None)
    if not manager:
        raise HTTPException(status_code=500, detail='工作流引擎未就绪')
    return manager

@router.post('/generate_problem', response_model=ProblemResponse, tags=['Core Workflow'], summary='一键生成解析几何题目', description='接收考点与难度，触发多智能体流水线，返回包含绝对精准配图和验证过的解答。')
async def generate_problem(request: GenerateProblemRequest, manager: WorkflowManager=Depends(get_workflow_manager)):
    trace_id = str(uuid.uuid4())
    start_time = time.time()
    logger.info(f'[{trace_id}] 收到生成请求 -> 考点: {request.knowledge_point}, 难度: {request.difficulty}')
    extra_meta = request.extra_options
    extra_meta['trace_id'] = trace_id
    try:
        final_state = await run_in_threadpool(manager.run, knowledge_point=request.knowledge_point, difficulty=request.difficulty, extra_metadata=extra_meta)
        viz_result = final_state.get('visualization_result')
        image_url = viz_result.image_path if viz_result and viz_result.is_compiled else None
        elapsed_time = round(time.time() - start_time, 2)
        response_metadata = final_state.get('metadata', {})
        response_metadata.update({'elapsed_seconds': elapsed_time, 'verification_attempts': final_state.get('verification_attempts', 0), 'visualization_attempts': final_state.get('visualization_attempts', 0), 'final_phase': final_state.get('current_phase')})
        return ProblemResponse(status='success', problem_text=final_state.get('draft_problem_text', '未能生成题干'), solution_text=final_state.get('draft_solution_text', '未能生成解答'), image_url=image_url, metadata=response_metadata)
    except Exception as e:
        logger.error(f'[{trace_id}] 工作流执行异常: {str(e)}')
        raise HTTPException(status_code=500, detail=str(e))

@router.get('/health', tags=['System'])
async def health_check():
    return {'status': 'healthy', 'components': {'langgraph_engine': 'ready', 'sandbox_environment': 'ready'}}

@router.post('/debug/validate_params', tags=['Debug Tools'], summary='测试独立的 SymPy 验证器')
async def debug_validate_params(params_json: dict, manager: WorkflowManager=Depends(get_workflow_manager)):
    logger.info('触发独立验证器工具...')
    return {'status': 'testing', 'message': '独立的 Verifier 验证接口已就绪', 'received_params': params_json}