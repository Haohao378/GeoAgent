import logging
from langgraph.graph import StateGraph, END
from .state import ProblemState
from .config import settings
from agents.router_agent import RouterAgent
from agents.generator_agent import GeneratorAgent
from agents.verifier_agent import VerifierAgent
from agents.visualizer_agent import VisualizerAgent
from agents.reviewer_agent import ReviewerAgent
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)
router_agent = RouterAgent()
generator_agent = GeneratorAgent()
verifier_agent = VerifierAgent()
visualizer_agent = VisualizerAgent()
reviewer_agent = ReviewerAgent()

def route_node(state: ProblemState) -> dict:
    logger.info(f"[Router] 分析考点: {state['knowledge_point']}, 难度: {state['difficulty']}")
    return router_agent.invoke(state)

def generator_node(state: ProblemState) -> dict:
    logger.info('[Generator] 生成题干与几何参数(或根据反馈进行修复)...')
    return generator_agent.invoke(state)

def verifier_node(state: ProblemState) -> dict:
    logger.info('[Verifier] 执行神经符号验证...')
    return verifier_agent.invoke(state)

def visualizer_node(state: ProblemState) -> dict:
    logger.info('[Visualizer] 执行绘图与图片生成...')
    return visualizer_agent.invoke(state)

def assembler_node(state: ProblemState) -> dict:
    logger.info('[Assembler] 组装最终试卷...')
    problem_text = state.get('draft_problem_text', '未能成功生成题干')
    solution_text = state.get('draft_solution_text', '未能成功生成解析')
    final_md = f'## 题目\n{problem_text}\n\n## 严谨解析\n{solution_text}'
    return {'final_output_markdown': final_md, 'current_phase': 'assembling'}

def reviewer_node(state: ProblemState) -> dict:
    return reviewer_agent.invoke(state)

def should_re_verify(state: ProblemState) -> str:
    v_result = state.get('verification_result')
    attempts = state.get('verification_attempts', 0)
    metadata = state.get('metadata', {})
    route_config = metadata.get('route_config', {})
    max_retries = route_config.get('max_verify_retries', settings.MAX_VERIFICATION_RETRIES)
    if v_result and v_result.is_valid:
        logger.info('✔️ 绝对数学验证通过！流转至 Visualizer 绘图。')
        return 'visualizer_node'
    else:
        if attempts >= max_retries:
            logger.warning(f'❌ 达到最大验证重试次数 ({max_retries})！强制流转至组装。')
            return 'assembler_node'
        error_log = v_result.error_traceback or ''
        if 'AssertionError' in error_log:
            logger.info('🔄 验证发现【数学逻辑矛盾】，退回 Generator 要求其修改几何参数！')
            return 'generator_node'
        else:
            logger.info('🔄 验证发现【Python代码语法/环境错误】，退回 Verifier 触发代码自我修复！')
            return 'verifier_node'

def should_review_or_retry(state: ProblemState) -> str:
    v_result = state.get('visualization_result')
    attempts = state.get('visualization_attempts', 0)
    if v_result and v_result.is_compiled:
        logger.info('✔️ 代码编译成功！流转至 VLM Reviewer 审查图片质量。')
        return 'reviewer_node'
    else:
        if attempts >= settings.MAX_VISUALIZATION_RETRIES:
            return 'assembler_node'
        return 'visualizer_node'

def should_assemble_or_redraw(state: ProblemState) -> str:
    v_result = state.get('visualization_result')
    attempts = state.get('visualization_attempts', 0)
    if not v_result or v_result.vlm_approved is not False:
        logger.info('✔️ VLM 视觉审查通过！流转至 Assembler。')
        return 'assembler_node'
    else:
        if attempts >= settings.MAX_VISUALIZATION_RETRIES:
            logger.warning('❌ VLM 多次驳回但已达重试上限，强行组装。')
            return 'assembler_node'
        logger.info('🔄 VLM 视觉审查不通过，退回 Visualizer 重新画图！')
        return 'visualizer_node'

class WorkflowManager:

    def __init__(self):
        self.workflow = StateGraph(ProblemState)
        self._build_graph()
        self.app = self.workflow.compile()

    def _build_graph(self):
        self.workflow.add_node('router_node', route_node)
        self.workflow.add_node('generator_node', generator_node)
        self.workflow.add_node('verifier_node', verifier_node)
        self.workflow.add_node('visualizer_node', visualizer_node)
        self.workflow.add_node('assembler_node', assembler_node)
        self.workflow.add_node('reviewer_node', reviewer_node)
        self.workflow.set_entry_point('router_node')
        self.workflow.add_edge('router_node', 'generator_node')
        self.workflow.add_edge('generator_node', 'verifier_node')
        self.workflow.add_conditional_edges('verifier_node', should_re_verify, {'visualizer_node': 'visualizer_node', 'generator_node': 'generator_node', 'verifier_node': 'verifier_node', 'assembler_node': 'assembler_node'})
        self.workflow.add_conditional_edges('visualizer_node', should_review_or_retry, {'reviewer_node': 'reviewer_node', 'visualizer_node': 'visualizer_node', 'assembler_node': 'assembler_node'})
        self.workflow.add_conditional_edges('reviewer_node', should_assemble_or_redraw, {'assembler_node': 'assembler_node', 'visualizer_node': 'visualizer_node'})
        self.workflow.add_edge('assembler_node', END)

    def run(self, knowledge_point: str, difficulty: str, extra_metadata: dict=None, callbacks: dict=None) -> dict:
        initial_state = ProblemState(knowledge_point=knowledge_point, difficulty=difficulty, strategy_route='', current_phase='init', draft_problem_text='', draft_solution_text='', geometry_parameters=None, verification_attempts=0, verification_result=None, verification_history=[], plot_code='', visualization_attempts=0, visualization_result=None, visualization_history=[], final_output_markdown='', metadata=extra_metadata or {})
        if callbacks:
            initial_state['metadata']['callbacks'] = callbacks
        logger.info(f'=== 开始流水线任务: {knowledge_point} [{difficulty}] ===')
        final_state = self.app.invoke(initial_state)
        logger.info('=== 流水线执行完毕 ===')
        return final_state