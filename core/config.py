import os
from typing import Optional, Dict, Any
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field

class Settings(BaseSettings):
    ENV: str = Field(default='development', description='运行环境: development/production')
    DEBUG_MODE: bool = Field(default=True, description='是否开启详细日志与调试模式')
    LLM_API_KEY: str = Field(default='your-api-key-here', description='大模型 API Key')
    LLM_BASE_URL: str = Field(default='https://api.openai.com/v1', description='大模型 Base URL')
    MAIN_MODEL_NAME: str = Field(default='gpt-4o', description='主力推理模型名称')
    FAST_MODEL_NAME: str = Field(default='gpt-4o-mini', description='轻量级路由/格式化模型名称')
    VLM_API_KEY: str = Field(default='your-qwen-api-key', description='视觉模型 API Key')
    VLM_BASE_URL: str = Field(default='https://dashscope.aliyuncs.com/compatible-mode/v1', description='VLM Base URL')
    VLM_MODEL_NAME: str = Field(default='qwen-vl-plus', description='视觉大模型名称')
    SANDBOX_TIMEOUT_SECONDS: int = Field(default=60, description='代码执行沙盒的最大超时时间')
    WORKSPACE_DIR: str = Field(default=os.path.join(os.getcwd(), 'workspace'), description='沙盒临时文件工作区')
    MAX_VERIFICATION_RETRIES: int = Field(default=3, description='数学神经符号验证最大重试次数')
    MAX_VISUALIZATION_RETRIES: int = Field(default=2, description='配图代码编译失败最大重试次数')
    EXTRA_KWARGS: Dict[str, Any] = Field(default_factory=dict, description='额外扩展配置')
    model_config = SettingsConfigDict(env_file='.env', env_file_encoding='utf-8', extra='ignore')
settings = Settings()
os.makedirs(settings.WORKSPACE_DIR, exist_ok=True)
os.makedirs(os.path.join(settings.WORKSPACE_DIR, 'temp_scripts'), exist_ok=True)
os.makedirs(os.path.join(settings.WORKSPACE_DIR, 'output_images'), exist_ok=True)