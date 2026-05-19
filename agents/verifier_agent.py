import os
import re
import logging
import subprocess
import uuid
from typing import Dict, Any, Tuple
from .base_agent import BaseAgent
from core.state import ProblemState, VerificationResult
from core.config import settings
from prompts.sympy_prompts import VERIFICATION_SYSTEM_PROMPT, build_verifier_user_prompt, build_verifier_retry_prompt, BLUEPRINT_SYSTEM_PROMPT, build_blueprint_user_prompt
logger = logging.getLogger(__name__)

class VerifierAgent(BaseAgent):

    def __init__(self):
        super().__init__()
        self.system_prompt = VERIFICATION_SYSTEM_PROMPT

    def invoke(self, state: ProblemState, **kwargs) -> dict:
        kp = state.get('knowledge_point', '')
        params = state.get('geometry_parameters')
        attempts = state.get('verification_attempts', 0) + 1
        callbacks = state.get('metadata', {}).get('callbacks')
        if callbacks and 'on_phase_start' in callbacks:
            callbacks['on_phase_start'](f'⚙️ 阶段 3a：神经符号显式参数快筛 (第 {attempts} 次试探)')
        logger.info(f'[VerifierAgent] 开始第 {attempts} 次神经符号参数验证...')
        if not params:
            error_msg = '缺少 geometry_parameters，无法验证。'
            if callbacks and 'on_phase_complete' in callbacks:
                callbacks['on_phase_complete'](f'**验证失败**：\n```text\n{error_msg}\n```')
            return self._build_failed_result(attempts, error_msg)
        params_json = params.model_dump_json(indent=2)
        v_result = state.get('verification_result')
        if v_result and (not v_result.is_valid):
            err_log = v_result.error_traceback or ''
            logger.warning('[VerifierAgent] 发现上一轮代码语法错误，触发 3a 代码自我修复(Self-Debugging)！')
            user_content = build_verifier_retry_prompt(kp, params_json, err_log)
        else:
            user_content = build_verifier_user_prompt(kp, params_json)
        messages = [{'role': 'system', 'content': self.system_prompt}, {'role': 'user', 'content': user_content}]
        response_text = self._call_deepseek_v4_pro(messages, temperature=0.2, callbacks=callbacks)
        python_code = self._extract_python_code(response_text)
        if not python_code:
            error_msg = '模型未能生成有效的 Python 代码块。'
            return self._build_failed_result(attempts, error_msg)
        is_valid, logs, need_blueprint = self._execute_in_sandbox(python_code, 'verifier_3a')
        if callbacks and 'on_phase_complete' in callbacks:
            status_emoji = '参数快筛通过' if is_valid else '参数验证失败'
            route_msg = ' -> **触发隐式深度验算**' if is_valid and need_blueprint else ' -> 无需深度验算'
            md_output = f'**[3a 显式验证] 生成的 SymPy 代码**：\n```python\n{python_code}\n```\n\n**执行结果 ({status_emoji}{route_msg})**：\n```text\n{logs}\n```'
            callbacks['on_phase_complete'](md_output)
        if is_valid and need_blueprint:
            if callbacks and 'on_phase_start' in callbacks:
                callbacks['on_phase_start'](f'🛠️ 阶段 3b：基于蓝图的代码求解验算 (隐式有解性证明)')
            logger.info('[VerifierAgent] 触发 3b 蓝图执行验证...')
            solution_text = state.get('draft_solution_text', '')
            problem_text = state.get('draft_problem_text', '')
            bp_user_content = build_blueprint_user_prompt(kp, params_json, problem_text, solution_text)
            bp_messages = [{'role': 'system', 'content': BLUEPRINT_SYSTEM_PROMPT}, {'role': 'user', 'content': bp_user_content}]
            bp_response_text = self._call_deepseek_v4_pro(bp_messages, temperature=0.1, callbacks=callbacks)
            bp_python_code = self._extract_python_code(bp_response_text)
            if bp_python_code:
                is_valid_3b, logs_3b, _ = self._execute_in_sandbox(bp_python_code, 'verifier_3b')
                is_valid = is_valid_3b
                logs = logs_3b
                if callbacks and 'on_phase_complete' in callbacks:
                    status_emoji_3b = '蓝图按步求解通过 (隐式条件成立)' if is_valid else '蓝图计算发现逻辑悖论'
                    md_output_3b = f'**[3b 隐式验证] 按步求解验算代码**：\n```python\n{bp_python_code}\n```\n\n**执行结果 ({status_emoji_3b})**：\n```text\n{logs_3b}\n```'
                    callbacks['on_phase_complete'](md_output_3b)
            else:
                is_valid = False
                logs = '无法生成 3b 的蓝图验证代码。'
                if callbacks and 'on_phase_complete' in callbacks:
                    callbacks['on_phase_complete'](f'**错误**：\n```text\n{logs}\n```')
        v_result = VerificationResult(is_valid=is_valid, error_traceback=logs if not is_valid else None, validated_parameters=params)
        return {'current_phase': 'verifying', 'verification_attempts': attempts, 'verification_result': v_result, 'verification_history': [f"Attempt {attempts}: {('Success' if is_valid else 'Failed - ' + logs[-200:])}"]}

    def _extract_python_code(self, text: str) -> str:
        match = re.search('```python\\n(.*?)\\n```', text, re.DOTALL | re.IGNORECASE)
        if match:
            return match.group(1).strip()
        if 'import sympy' in text:
            return text.strip()
        return ''

    def _execute_in_sandbox(self, code: str, prefix: str) -> Tuple[bool, str, bool]:
        script_name = f'{prefix}_{uuid.uuid4().hex[:8]}.py'
        script_path = os.path.join(settings.WORKSPACE_DIR, 'temp_scripts', script_name)
        need_blueprint = False
        try:
            with open(script_path, 'w', encoding='utf-8') as f:
                f.write(code)
        except Exception as e:
            return (False, f'写入沙盒文件失败: {str(e)}', False)
        try:
            result = subprocess.run(['python', script_path], capture_output=True, text=True, timeout=settings.SANDBOX_TIMEOUT_SECONDS)
            stdout = result.stdout.strip()
            stderr = result.stderr.strip()
            if result.returncode == 0:
                match = re.search('\\{"status":\\s*"SUCCESS",\\s*"need_blueprint_execution":\\s*(true|false|True|False)\\}', stdout, re.IGNORECASE)
                if match:
                    logger.info(f'[VerifierAgent] 沙盒执行成功！脚本: {script_name}')
                    need_bp_str = match.group(1).lower()
                    need_blueprint = need_bp_str == 'true'
                    return (True, stdout, need_blueprint)
                if 'BLUEPRINT_SUCCESS' in stdout or 'VERIFICATION_SUCCESS' in stdout:
                    logger.info(f'[VerifierAgent] 沙盒执行成功！脚本: {script_name}')
                    return (True, stdout, False)
            logger.warning(f'[VerifierAgent] 沙盒执行报错或断言失败！')
            full_error = f'STDOUT:\n{stdout}\n\nSTDERR:\n{stderr}'
            return (False, full_error, False)
        except subprocess.TimeoutExpired:
            return (False, f'代码执行超时 (超过 {settings.SANDBOX_TIMEOUT_SECONDS} 秒)，可能是无限循环或计算过于复杂。', False)
        except Exception as e:
            return (False, f'沙盒执行发生未知异常: {str(e)}', False)

    def _build_failed_result(self, attempts: int, error_msg: str) -> dict:
        return {'current_phase': 'verifying', 'verification_attempts': attempts, 'verification_result': VerificationResult(is_valid=False, error_traceback=error_msg), 'verification_history': [f'Attempt {attempts}: {error_msg}']}