import os
import re
import logging
import subprocess
import uuid
from typing import Dict, Any, Tuple
from .base_agent import BaseAgent
from core.state import ProblemState, VisualizationResult
from core.config import settings
from prompts.code_prompts import VISUALIZER_SYSTEM_PROMPT, build_visualizer_normal_prompt, build_visualizer_retry_prompt
logger = logging.getLogger(__name__)

class VisualizerAgent(BaseAgent):

    def __init__(self):
        super().__init__()
        self.system_prompt = VISUALIZER_SYSTEM_PROMPT

    def invoke(self, state: ProblemState, **kwargs) -> dict:
        params = state.get('geometry_parameters')
        attempts = state.get('visualization_attempts', 0) + 1
        img_filename = f'plot_{uuid.uuid4().hex[:8]}.png'
        img_path = os.path.join(settings.WORKSPACE_DIR, 'output_images', img_filename)
        img_path_safe = img_path.replace('\\', '/')
        callbacks = state.get('metadata', {}).get('callbacks')
        if callbacks and 'on_phase_start' in callbacks:
            callbacks['on_phase_start'](f'阶段四：跨媒体精准绘图 (第 {attempts} 次编译)')
        logger.info(f'[VisualizerAgent] 开始第 {attempts} 次尝试科学绘图...')
        v_result = state.get('visualization_result')
        from prompts.code_prompts import build_visualizer_retry_prompt, build_visualizer_normal_prompt
        params_json = params.model_dump_json(indent=2) if params else '无'
        if v_result and (not v_result.is_compiled):
            logger.warning('发现上一轮绘图代码编译错误，进入自动 Debug 模式。')
            user_content = build_visualizer_retry_prompt(v_result.compile_log, img_path_safe, params_json)
        else:
            user_content = build_visualizer_normal_prompt(params_json, img_path_safe)
        messages = [{'role': 'system', 'content': self.system_prompt}, {'role': 'user', 'content': user_content}]
        response_text = self._call_deepseek_v4_pro(messages, temperature=0.3, callbacks=callbacks)
        python_code = self._extract_python_code(response_text)
        current_plot_code = python_code
        if not python_code:
            error_msg = '未能生成绘图 Python 代码块。'
            if callbacks and 'on_phase_complete' in callbacks:
                callbacks['on_phase_complete'](f'**错误**：{error_msg}')
            return self._build_failed_result(attempts, error_msg, current_plot_code)
        is_compiled, logs = self._execute_plot_in_sandbox(python_code, img_path)
        if callbacks and 'on_phase_complete' in callbacks:
            status_emoji = '渲染成功' if is_compiled else '渲染失败，准备退回 Debug'
            md_output = f'**生成的 Matplotlib 渲染代码**：\n```python\n{current_plot_code}\n```\n\n**沙盒执行结果 ({status_emoji})**：\n```text\n{logs}\n```'
            callbacks['on_phase_complete'](md_output)
        viz_result = VisualizationResult(is_compiled=is_compiled, image_path=img_path if is_compiled else None, compile_log=logs if not is_compiled else None)
        return {'current_phase': 'visualizing', 'plot_code': current_plot_code, 'visualization_attempts': attempts, 'visualization_result': viz_result, 'visualization_history': [f"Attempt {attempts}: {('Success' if is_compiled else 'Compile Error')}"]}

    def _extract_python_code(self, text: str) -> str:
        match = re.search('```python\\n(.*?)\\n```', text, re.DOTALL | re.IGNORECASE)
        if match:
            return match.group(1).strip()
        if 'import matplotlib' in text:
            return text.strip()
        return ''

    def _execute_plot_in_sandbox(self, code: str, expected_img_path: str) -> Tuple[bool, str]:
        script_name = f'plot_runner_{uuid.uuid4().hex[:8]}.py'
        script_path = os.path.join(settings.WORKSPACE_DIR, 'temp_scripts', script_name)
        try:
            with open(script_path, 'w', encoding='utf-8') as f:
                f.write(code)
        except Exception as e:
            return (False, f'写入绘图沙盒文件失败: {str(e)}')
        try:
            result = subprocess.run(['python', script_path], capture_output=True, text=True, timeout=settings.SANDBOX_TIMEOUT_SECONDS)
            if result.returncode == 0 and os.path.exists(expected_img_path):
                logger.info(f'[VisualizerAgent] 绘图代码执行成功！图片已落盘: {expected_img_path}')
                return (True, '绘图成功')
            else:
                logger.warning(f'[VisualizerAgent] 绘图代码执行报错或图片未生成！')
                full_error = f'STDOUT:\n{result.stdout.strip()}\n\nSTDERR:\n{result.stderr.strip()}'
                if result.returncode == 0:
                    full_error += '\n\nError: 程序未报错，但未能在约定路径发现图片文件，请检查 savefig 的使用！'
                return (False, full_error)
        except subprocess.TimeoutExpired:
            return (False, f'绘图执行超时 (超过 {settings.SANDBOX_TIMEOUT_SECONDS} 秒)。')
        except Exception as e:
            return (False, f'绘图执行发生未知异常: {str(e)}')

    def _build_failed_result(self, attempts: int, error_msg: str, plot_code: str) -> dict:
        return {'current_phase': 'visualizing', 'plot_code': plot_code, 'visualization_attempts': attempts, 'visualization_result': VisualizationResult(is_compiled=False, compile_log=error_msg), 'visualization_history': [f'Attempt {attempts}: {error_msg}']}