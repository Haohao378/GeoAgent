import logging
from .base_agent import BaseAgent
from core.state import ProblemState
from prompts.router_prompts import ROUTER_SYSTEM_PROMPT
logger = logging.getLogger(__name__)

class RouterAgent(BaseAgent):

    def __init__(self):
        super().__init__()
        self.system_prompt = ROUTER_SYSTEM_PROMPT

    def invoke(self, state: ProblemState, **kwargs) -> dict:
        kp = state.get('knowledge_point', '未知知识点')
        diff = state.get('difficulty', 'medium')
        callbacks = state.get('metadata', {}).get('callbacks')
        if callbacks and 'on_phase_start' in callbacks:
            callbacks['on_phase_start']('阶段一：系统路由与难度评估')
        logger.info(f"[RouterAgent] 正在评估复杂度: 知识点='{kp}', 难度='{diff}'")
        messages = [{'role': 'system', 'content': self.system_prompt}, {'role': 'user', 'content': f'知识点：{kp}\n难度：{diff}\n请输出 JSON 策略规划。'}]
        response_text = self._call_deepseek_v4_pro(messages, temperature=0.3, require_json=True, callbacks=callbacks)
        parsed_data = self._safe_parse_json(response_text)
        route = parsed_data.get('strategy_route', 'deliberative')
        analysis = parsed_data.get('complexity_analysis', '无分析')
        if route == 'confident':
            route_config = {'reasoning_effort': 'low', 'max_verify_retries': 2, 'max_viz_retries': 2, 'vlm_strictness': 'loose', 'vlm_reasoning': False, 'vlm_thinking_budget': 0}
        elif route == 'exploratory':
            route_config = {'reasoning_effort': 'high', 'max_verify_retries': 5, 'max_viz_retries': 3, 'vlm_strictness': 'strict', 'vlm_reasoning': True, 'vlm_thinking_budget': 1024}
        else:
            route_config = {'reasoning_effort': 'medium', 'max_verify_retries': 3, 'max_viz_retries': 3, 'vlm_strictness': 'normal', 'vlm_reasoning': False, 'vlm_thinking_budget': 0}
        logger.info(f'[RouterAgent] 路由分析: {analysis}')
        logger.info(f'[RouterAgent] 决策结果: ---> {route.upper()} <---')
        if callbacks and 'on_phase_complete' in callbacks:
            md_output = f'**复杂度分析**：{analysis}\n\n**分配策略 (Strategy Route)**：`{route.upper()}`\n\n**系统资源调度指令**：\n```json\n{route_config}\n```'
            callbacks['on_phase_complete'](md_output)
        new_metadata = state.get('metadata', {})
        new_metadata['router_analysis'] = analysis
        new_metadata['route_config'] = route_config
        return {'strategy_route': route, 'current_phase': 'routing', 'metadata': new_metadata}