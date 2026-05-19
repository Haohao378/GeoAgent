from typing import Dict, Any, Optional
from pydantic import BaseModel, Field

class GenerateProblemRequest(BaseModel):
    knowledge_point: str = Field(..., example='双曲线与直线的相交弦长问题', description='目标考点/知识点')
    difficulty: str = Field(default='medium', example='hard', description='难度等级: simple, medium, hard')
    extra_options: Dict[str, Any] = Field(default_factory=dict, description="额外配置，如 {'force_strategy': 'exploratory', 'enable_vlm_review': True}")

class ProblemResponse(BaseModel):
    status: str = Field(default='success', description='响应状态')
    problem_text: str = Field(..., description='包含严谨 LaTeX 格式的最终题干')
    solution_text: str = Field(..., description='逐步推导的标准解析')
    image_url: Optional[str] = Field(default=None, description='生成的精确配图路径或图床 URL')
    metadata: Dict[str, Any] = Field(default_factory=dict, description='执行过程的技术元数据（重试次数、使用的路由策略、Token消耗等）')

class ErrorResponse(BaseModel):
    status: str = Field(default='error', description='响应状态恒为 error')
    error_message: str = Field(..., description='错误原因的人类可读描述')
    error_code: int = Field(default=500, description='内部错误码')
    trace_id: Optional[str] = Field(default=None, description='请求链路追踪 ID，方便查日志')