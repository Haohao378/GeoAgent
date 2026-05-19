import re
import logging
from typing import List, Dict, Any
logger = logging.getLogger(__name__)

class MathParser:

    @staticmethod
    def clean_latex_string(raw_str: str, **kwargs) -> str:
        if not raw_str:
            return ''
        cleaned = re.sub('\\\\\\\\([a-zA-Z]+)', '\\\\\\1', raw_str)
        cleaned = cleaned.strip()
        if cleaned.startswith('```latex'):
            cleaned = cleaned[8:]
        if cleaned.endswith('```'):
            cleaned = cleaned[:-3]
        return cleaned.strip()

    @staticmethod
    def extract_all_formulas(text: str, **kwargs) -> Dict[str, List[str]]:
        results = {'inline': [], 'block': []}
        block_pattern = '\\$\\$(.*?)\\$\\$|\\\\\\[(.*?)\\\\\\]|\\\\begin\\{equation\\}(.*?)\\\\end\\{equation\\}'
        blocks = re.findall(block_pattern, text, re.DOTALL)
        for match_tuple in blocks:
            valid_match = next((m for m in match_tuple if m))
            results['block'].append(valid_match.strip())
        text_without_blocks = re.sub(block_pattern, '', text, flags=re.DOTALL)
        inline_pattern = '\\$(.*?)\\$|\\\\\\((.*?)\\\\\\)'
        inlines = re.findall(inline_pattern, text_without_blocks)
        for match_tuple in inlines:
            valid_match = next((m for m in match_tuple if m))
            results['inline'].append(valid_match.strip())
        return results

    @staticmethod
    def validate_bracket_balance(math_expr: str, **kwargs) -> bool:
        stack = []
        brackets = {'}': '{', ')': '(', ']': '['}
        clean_expr = re.sub('\\\\[{()}]', '', math_expr)
        for char in clean_expr:
            if char in brackets.values():
                stack.append(char)
            elif char in brackets.keys():
                if not stack or stack.pop() != brackets[char]:
                    logger.debug(f"[MathParser] 括号不匹配检测: 发现多余的或错位的 '{char}'")
                    return False
        if len(stack) > 0:
            logger.debug(f'[MathParser] 括号不匹配检测: 缺少闭合括号对应于 {stack}')
            return False
        return True

    @staticmethod
    def normalize_equations(equations: List[str], **kwargs) -> List[str]:
        normalized = []
        for eq in equations:
            clean_eq = MathParser.clean_latex_string(eq)
            normalized.append(clean_eq)
        return normalized