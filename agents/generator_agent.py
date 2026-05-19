import logging
from .base_agent import BaseAgent
from core.state import ProblemState, GeometryParameters
from prompts.generator_prompts import GENERATOR_SYSTEM_PROMPT, build_generator_normal_prompt, build_generator_retry_prompt
logger = logging.getLogger(__name__)

class GeneratorAgent(BaseAgent):

    def __init__(self):
        super().__init__()
        self.system_prompt = GENERATOR_SYSTEM_PROMPT

    def invoke(self, state: ProblemState, **kwargs) -> dict:
        callbacks = state.get('metadata', {}).get('callbacks')
        if callbacks and 'on_phase_start' in callbacks:
            callbacks['on_phase_start']('阶段二：认知出题与强类型剥离')
        kp = state.get('knowledge_point')
        diff = state.get('difficulty')
        strategy = state.get('strategy_route')
        v_result = state.get('verification_result')
        if v_result and (not v_result.is_valid):
            logger.warning('[GeneratorAgent] 接收到 Verifier 反馈的报错日志，启动 Self-Debugging...')
            error_log = v_result.error_traceback
            params_dump = state.get('geometry_parameters', {}).model_dump() if state.get('geometry_parameters') else '无'
            user_content = build_generator_retry_prompt(kp, params_dump, error_log)
        else:
            logger.info('[GeneratorAgent] 开始基于布鲁姆认知体系生成初版题目...')
            user_content = build_generator_normal_prompt(kp, diff, strategy)
        messages = [{'role': 'system', 'content': self.system_prompt}, {'role': 'user', 'content': user_content}]
        response_text = self._call_deepseek_v4_pro(messages, temperature=0.6, require_json=True, callbacks=callbacks)
        parsed_data = self._safe_parse_json(response_text)
        draft_problem_text = parsed_data.get('draft_problem_text', '题干生成失败')
        draft_solution_text = parsed_data.get('draft_solution_text', '解答生成失败')
        raw_params = parsed_data.get('geometry_parameters', {})
        try:
            geometry_parameters = GeometryParameters(**raw_params)
        except Exception as e:
            logger.error(f'[GeneratorAgent] Pydantic 解析几何参数失败: {str(e)}')
            geometry_parameters = GeometryParameters(curve_type=raw_params.get('curve_type', 'unknown'), equations=raw_params.get('equations', []), key_points=raw_params.get('key_points', {}), constraints=raw_params.get('constraints', []))
        logger.info(f'[GeneratorAgent] 生成完毕！题干摘录: {draft_problem_text[:30]}...')
        logger.debug(f'[GeneratorAgent] 提取参数: {geometry_parameters.model_dump()}')
        if callbacks and 'on_phase_complete' in callbacks:
            md_output = f'**生成题干**：\n{draft_problem_text}\n\n**提取参数**：\n```json\n{geometry_parameters.model_dump_json(indent=2)}\n```'
            callbacks['on_phase_complete'](md_output)
        return {'current_phase': 'generating', 'draft_problem_text': draft_problem_text, 'draft_solution_text': draft_solution_text, 'geometry_parameters': geometry_parameters}