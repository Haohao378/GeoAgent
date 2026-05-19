import os
import time
import logging
import subprocess
import uuid
from typing import Dict, Any, Optional
from pydantic import BaseModel, Field
from core.config import settings
logger = logging.getLogger(__name__)

class SandboxResult(BaseModel):
    success: bool = Field(..., description='是否执行成功且无报错')
    stdout: str = Field(..., description='标准输出')
    stderr: str = Field(..., description='标准错误')
    execution_time_sec: float = Field(..., description='实际执行耗时(秒)')
    temp_file_path: Optional[str] = Field(None, description='执行的临时文件路径')

class CodeSandbox:

    def __init__(self, workspace_dir: Optional[str]=None):
        self.workspace = workspace_dir or os.path.join(settings.WORKSPACE_DIR, 'temp_scripts')
        os.makedirs(self.workspace, exist_ok=True)

    def execute_python(self, code: str, timeout: int=settings.SANDBOX_TIMEOUT_SECONDS, env_vars: Optional[Dict[str, str]]=None, cleanup: bool=False, **kwargs) -> SandboxResult:
        script_name = f'sandbox_{uuid.uuid4().hex[:8]}.py'
        script_path = os.path.join(self.workspace, script_name)
        run_env = os.environ.copy()
        if env_vars:
            run_env.update(env_vars)
        try:
            with open(script_path, 'w', encoding='utf-8') as f:
                f.write(code)
            logger.debug(f'[CodeSandbox] 准备执行脚本: {script_path}，超时时间: {timeout}s')
            start_time = time.time()
            result = subprocess.run(['python', script_path], capture_output=True, text=True, timeout=timeout, env=run_env)
            execution_time = time.time() - start_time
            success = result.returncode == 0
            return SandboxResult(success=success, stdout=result.stdout.strip(), stderr=result.stderr.strip(), execution_time_sec=round(execution_time, 3), temp_file_path=script_path)
        except subprocess.TimeoutExpired as e:
            execution_time = time.time() - start_time
            logger.warning(f'[CodeSandbox] 执行超时 ({timeout}s)! 可能是死循环。')
            return SandboxResult(success=False, stdout=e.stdout.decode('utf-8', errors='ignore') if e.stdout else '', stderr=f'TimeoutExpired: The script exceeded the {timeout} seconds limit.', execution_time_sec=round(execution_time, 3), temp_file_path=script_path)
        except Exception as e:
            logger.error(f'[CodeSandbox] 沙盒系统级别异常: {str(e)}')
            return SandboxResult(success=False, stdout='', stderr=f'SystemError: {str(e)}', execution_time_sec=0.0, temp_file_path=script_path)
        finally:
            if cleanup and os.path.exists(script_path):
                try:
                    os.remove(script_path)
                except Exception as e:
                    logger.warning(f'[CodeSandbox] 清理临时文件失败: {str(e)}')