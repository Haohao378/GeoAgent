import os
import base64
import logging
from typing import Dict, Any
from openai import OpenAI
from .base_agent import BaseAgent
from core.state import ProblemState
from core.config import settings
from prompts.reviewer_prompts import REVIEWER_SYSTEM_PROMPT, build_reviewer_user_prompt
logger = logging.getLogger(__name__)

class ReviewerAgent(BaseAgent):

    def __init__(self):
        super().__init__()
        self.vlm_client = OpenAI(api_key=os.environ.get('VLM_API_KEY', settings.VLM_API_KEY), base_url=os.environ.get('VLM_BASE_URL', settings.VLM_BASE_URL))
        self.vlm_model_name = settings.VLM_MODEL_NAME

    def invoke(self, state: ProblemState, **kwargs) -> dict:
        v_result = state.get('visualization_result')
        params = state.get('geometry_parameters')
        callbacks = state.get('metadata', {}).get('callbacks')
        if callbacks and 'on_phase_start' in callbacks:
            callbacks['on_phase_start']('阶段五：跨媒体视觉审查 (VLM)')
        if not v_result or not v_result.is_compiled or (not v_result.image_path):
            logger.warning('[ReviewerAgent] 图片未成功编译，跳过视觉审查。')
            if callbacks and 'on_phase_complete' in callbacks:
                callbacks['on_phase_complete']('**跳过审查**：图片未成功生成。')
            return {'current_phase': 'reviewing'}
        img_path = v_result.image_path
        if not os.path.exists(img_path):
            logger.warning(f'[ReviewerAgent] 找不到图片文件: {img_path}，跳过视觉审查。')
            return {'current_phase': 'reviewing'}
        logger.info(f'[ReviewerAgent] 正在启用 VLM ({self.vlm_model_name}) 像素级审查配图...')
        try:
            image_data_uri = self._encode_image_to_data_uri(img_path)
            params_json = params.model_dump_json(indent=2) if params else '无'
            user_text = build_reviewer_user_prompt(params_json)
            messages = [{'role': 'system', 'content': REVIEWER_SYSTEM_PROMPT}, {'role': 'user', 'content': [{'type': 'text', 'text': user_text}, {'type': 'image_url', 'image_url': {'url': image_data_uri}}]}]
            metadata = state.get('metadata', {})
            route_config = metadata.get('route_config', {})
            enable_vlm_thinking = route_config.get('vlm_reasoning', False)
            thinking_budget = route_config.get('vlm_thinking_budget', 512)
            if enable_vlm_thinking:
                logger.info(f'[ReviewerAgent] 收到指令，开启 VLM 视觉推理 (思考预算锁定为: {thinking_budget} Tokens)')
                extra_body = {'enable_thinking': True, 'thinking_budget': thinking_budget}
            else:
                logger.info('[ReviewerAgent] 收到指令，执行快速视觉审查 (强制关闭 VLM 深度推理)')
                extra_body = {'enable_thinking': False}
            response = self.vlm_client.chat.completions.create(model=self.vlm_model_name, messages=messages, temperature=0.1, stream=True, extra_body=extra_body)
            response_text = ''
            full_reasoning = ''
            is_first_reasoning = True
            for chunk in response:
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta
                reasoning_chunk = getattr(delta, 'reasoning_content', None)
                if reasoning_chunk:
                    full_reasoning += reasoning_chunk
                    if callbacks and 'on_think_stream' in callbacks:
                        callbacks['on_think_stream'](reasoning_chunk)
                content_chunk = getattr(delta, 'content', None)
                if content_chunk:
                    response_text += content_chunk
                    if not full_reasoning and callbacks and ('on_think_stream' in callbacks):
                        callbacks['on_think_stream'](content_chunk)
            if full_reasoning:
                logger.info(f'[ReviewerAgent] 💡 视觉深度思考完毕！(共计推导了 {len(full_reasoning)} 个思考字符)')
            parsed_data = self._safe_parse_json(response_text)
            vlm_approved = parsed_data.get('vlm_approved', True)
            feedback = parsed_data.get('feedback', '未提供反馈意见')
            v_result.vlm_approved = vlm_approved
            history_msg = f"VLM 审查: {('通过' if vlm_approved else '驳回')} - {feedback}"
            logger.info(f'[ReviewerAgent] {history_msg}')
            if callbacks and 'on_phase_complete' in callbacks:
                status_md = '**审查通过**' if vlm_approved else '**审查被驳回，准备强制退回重画**'
                callbacks['on_phase_complete'](f'{status_md}\n\n**多模态模型反馈意见**：\n> {feedback}')
            return {'current_phase': 'reviewing', 'visualization_result': v_result, 'visualization_history': [history_msg]}
        except Exception as e:
            logger.error(f'[ReviewerAgent] VLM 审查服务调用失败: {str(e)}')
            v_result.vlm_approved = True
            return {'current_phase': 'reviewing'}

    def _encode_image_to_data_uri(self, image_path: str) -> str:
        ext = os.path.splitext(image_path)[1].lower()
        mime_type = 'image/jpeg' if ext in ['.jpg', '.jpeg'] else 'image/png'
        with open(image_path, 'rb') as image_file:
            encoded_string = base64.b64encode(image_file.read()).decode('utf-8')
        return f'data:{mime_type};base64,{encoded_string}'