from typing import List, Dict, Any, Optional, Union
from pydantic import BaseModel, Field, ConfigDict

class GeometryParameters(BaseModel):
    curve_type: Union[str, List[str]] = Field(default='', description='曲线类型，如：ellipse (椭圆), hyperbola (双曲线), parabola (抛物线)，若是多个请返回列表')
    equations: List[str] = Field(default_factory=list, description='相关的 LaTeX 方程组文本')
    key_points: Dict[str, List[Union[float, str]]] = Field(default_factory=dict, description="关键点坐标映射，如 {'F1': [-2.0, 0.0], 'A': ['3+2*sqrt(2)', '1.5']}")
    constraints: List[str] = Field(default_factory=list, description="解题必须满足的约束条件 (例如: 'a > b > 0', '\\Delta > 0')")
    additional_attributes: Dict[str, Any] = Field(default_factory=dict, description='附加属性字典，预留扩展口')
    model_config = ConfigDict(extra='ignore')

class VerificationResult(BaseModel):
    is_valid: bool = Field(default=False, description='方程是否有解，逻辑是否闭环')
    error_traceback: Optional[str] = Field(default=None, description='若失败，返回 Python/SymPy 的详细报错日志 (Traceback)')
    validated_parameters: Optional[GeometryParameters] = Field(default=None, description='经过代码推导或修正后的最终安全参数')
    execution_time_ms: float = Field(default=0.0, description='沙盒验证消耗的时间 (毫秒)')

class VisualizationResult(BaseModel):
    is_compiled: bool = Field(default=False, description='绘图代码是否编译成功且图片已落盘')
    image_path: Optional[str] = Field(default=None, description='生成的图片本地绝对路径')
    compile_log: Optional[str] = Field(default=None, description='编译过程日志，若报错则用于反馈给大模型 Debug')
    vlm_approved: Optional[bool] = Field(default=None, description='图片是否通过了视觉多模态大模型的最终一致性审核')