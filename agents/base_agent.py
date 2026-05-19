import os
import json
import re
import logging
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from openai import OpenAI
from core.state import ProblemState
from core.config import settings
logger = logging.getLogger(__name__)

class BaseAgent(ABC):

    def __init__(self):
        api_key = os.environ.get('DEEPSEEK_API_KEY', settings.LLM_API_KEY)
        base_url = os.environ.get('DEEPSEEK_BASE_URL', settings.LLM_BASE_URL)
        self.client = OpenAI(api_key=api_key, base_url=base_url)
        self.model_name = settings.MAIN_MODEL_NAME

    @abstractmethod
    def invoke(self, state: ProblemState, **kwargs) -> dict:
        raise NotImplementedError('子类必须实现 invoke 方法')

    def _call_deepseek_v4_pro(self, messages: List[Dict[str, str]], temperature: float=0.7, require_json: bool=False, callbacks: Optional[Dict]=None, state_metadata: Optional[Dict]=None) -> str:
        effort = 'high'
        if state_metadata and 'route_config' in state_metadata:
            effort = state_metadata['route_config'].get('reasoning_effort', 'high')
        try:
            response = self.client.chat.completions.create(model=self.model_name, messages=messages, temperature=temperature, stream=True, reasoning_effort=effort)
            full_content = ''
            full_reasoning = ''
            is_first_reasoning = True
            for chunk in response:
                delta = chunk.choices[0].delta
                reasoning_chunk = getattr(delta, 'reasoning_content', None)
                if reasoning_chunk:
                    if callbacks and 'on_think_stream' in callbacks:
                        callbacks['on_think_stream'](reasoning_chunk)
                    if is_first_reasoning:
                        logger.info('🤔 模型正在深度思考：')
                        is_first_reasoning = False
                    full_reasoning += reasoning_chunk
                    print(reasoning_chunk, end='', flush=True)
                content_chunk = getattr(delta, 'content', None)
                if content_chunk:
                    if not is_first_reasoning and len(full_content) == 0:
                        print()
                    if callbacks and 'on_content_stream' in callbacks:
                        callbacks['on_content_stream'](content_chunk)
                    full_content += content_chunk
            if full_reasoning:
                print()
                logger.info(f'💡 思考完毕！(共计推导了 {len(full_reasoning)} 个思考字符)')
            return full_content
        except Exception as e:
            logger.error(f'调用大模型 API 发生异常: {str(e)}')
            raise e

    def _safe_parse_json(self, text: str) -> Dict[str, Any]:
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            match = re.search('```(?:json)?\\s*(.*?)\\s*```', text, re.DOTALL)
            if match:
                try:
                    return json.loads(match.group(1))
                except json.JSONDecodeError as e:
                    logger.error(f'提取出代码块后 JSON 解析失败: {str(e)}')
            cleaned_text = text.strip().strip('`').strip()
            try:
                return json.loads(cleaned_text)
            except Exception as e:
                logger.error(f'彻底无法解析 JSON: {cleaned_text}')
                return {}