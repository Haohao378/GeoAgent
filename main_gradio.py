import os
import re
import queue
import threading
import logging
import gradio as gr
logging.getLogger('httpx').setLevel(logging.WARNING)
logging.getLogger('httpcore').setLevel(logging.WARNING)
logging.getLogger('openai').setLevel(logging.WARNING)
from core.graph_builder import WorkflowManager
from core.config import settings

def format_math_for_markdown(text: str) -> str:
    if not text:
        return ''
    protected_blocks = []

    def protect_math(match):
        protected_blocks.append(match.group(0))
        return f'__MATH_BLOCK_{len(protected_blocks) - 1}__'
    text = re.sub('\\$\\$.*?\\$\\$', protect_math, text, flags=re.DOTALL)
    protected_inlines = []

    def protect_inline(match):
        protected_inlines.append(match.group(0))
        return f'__MATH_INLINE_{len(protected_inlines) - 1}__'
    text = re.sub('(?<!\\$)\\$.*?\\$(?!\\$)', protect_inline, text, flags=re.DOTALL)
    text = re.sub('\\\\\\[.*?\\\\\\]', protect_inline, text, flags=re.DOTALL)
    pattern = re.compile('(\\\\begin\\{([a-zA-Z0-9*]+)\\}.*?\\\\end\\{\\2\\})', re.DOTALL)
    text = pattern.sub('$$\\n\\1\\n$$', text)
    for i, block in enumerate(protected_blocks):
        text = text.replace(f'__MATH_BLOCK_{i}__', block)
    for i, inline in enumerate(protected_inlines):
        text = text.replace(f'__MATH_INLINE_{i}__', inline)
    return text
CUSTOM_CSS = "\nfooter {visibility: hidden !important;}\n\n#console_area {\n    background-color: #F8F9FA;\n    border: 1px solid #DEE2E6;\n    border-radius: 6px;\n    padding: 20px;\n    font-family: Consolas, Monaco, monospace;\n    font-size: 14px;\n    line-height: 1.6;\n    max-height: 600px;\n    overflow-y: auto;\n}\n\ndetails {\n    margin: 10px 0;\n    padding: 10px;\n    background-color: #E9ECEF;\n    border-left: 4px solid #ADB5BD;\n    border-radius: 4px;\n}\nsummary {\n    cursor: pointer;\n    font-weight: 600;\n    outline: none;\n}\ndetails > div {\n    margin-top: 10px;\n    font-size: 13px;\n    font-style: italic;\n    white-space: pre-wrap;\n}\n\n#exam_paper {\n    background-color: #FFFFFF;\n    padding: 40px 60px;\n    border: 1px solid #E0E0E0;\n    box-shadow: 0 4px 12px rgba(0,0,0,0.05);\n    border-radius: 4px;\n}\n.exam_title {\n    text-align: center;\n    font-family: 'SimSun', serif;\n    font-size: 26px;\n    font-weight: bold;\n    margin-bottom: 30px;\n}\n.exam_content {\n    font-family: 'Times New Roman', 'SimSun', serif;\n    font-size: 16px;\n    line-height: 1.8;\n}\n"

class GradioStreamer:

    def __init__(self):
        self.q = queue.Queue()
        self.is_thinking = False

    def on_phase_start(self, phase_name: str):
        self._close_thinking_if_needed()
        self.q.put(f'\n### {phase_name}\n')

    def on_think_stream(self, text: str):
        if not self.is_thinking:
            self.q.put('\n<details open><summary>模型推导过程</summary><div>')
            self.is_thinking = True
        self.q.put(text)

    def on_content_stream(self, text: str):
        self._close_thinking_if_needed()

    def on_phase_complete(self, final_text: str):
        self._close_thinking_if_needed()
        self.q.put(f'\n{final_text}\n\n---\n')

    def _close_thinking_if_needed(self):
        if self.is_thinking:
            self.q.put('</div></details>\n\n')
            self.is_thinking = False

def save_to_markdown(problem_html, img_path, solution_html):
    import os
    from core.config import settings
    out_path = os.path.join(settings.WORKSPACE_DIR, 'saved_exam.md')
    p_text = problem_html if problem_html else '无题干'
    s_text = solution_html if solution_html else '无解析'
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write('# 智能生成试题\n\n')
        f.write('## 题干\n' + p_text + '\n\n')
        if img_path and os.path.exists(img_path):
            f.write(f'## 配图\n![配图]({img_path})\n\n')
        f.write('## 解析\n' + s_text + '\n')
    gr.Info(f'试卷已成功保存至: {out_path}')

def generate_pipeline(kp: str, diff: str):
    streamer = GradioStreamer()
    manager = WorkflowManager()

    def _run_target():
        try:
            callbacks = {'on_phase_start': streamer.on_phase_start, 'on_think_stream': streamer.on_think_stream, 'on_content_stream': streamer.on_content_stream, 'on_phase_complete': streamer.on_phase_complete}
            diff_en = {'基础': 'simple', '中等': 'medium', '压轴': 'hard'}.get(diff, 'medium')
            final_state = manager.run(knowledge_point=kp, difficulty=diff_en, callbacks=callbacks)
            streamer.q.put({'DONE': True, 'state': final_state})
        except Exception as e:
            streamer.q.put({'ERROR': str(e)})
    threading.Thread(target=_run_target, daemon=True).start()
    console_html = ''
    yield (console_html, gr.update(visible=False), '', None, '')
    while True:
        try:
            item = streamer.q.get(timeout=600)
            if isinstance(item, dict):
                if 'DONE' in item:
                    state = item['state']
                    problem_text = state.get('draft_problem_text', '未能生成题干')
                    solution_text = state.get('draft_solution_text', '未能生成解析')
                    problem_text = format_math_for_markdown(problem_text)
                    solution_text = format_math_for_markdown(solution_text)
                    viz_result = state.get('visualization_result')
                    img_path = viz_result.image_path if viz_result and viz_result.is_compiled and os.path.exists(viz_result.image_path) else None
                    display_img_path = None
                    if img_path:
                        from PIL import Image
                        try:
                            display_img_path = img_path.replace('.png', '_display.png')
                            with Image.open(img_path) as img:
                                w, h = img.size
                                resized_img = img.resize((w // 4, h // 4), Image.Resampling.LANCZOS)
                                resized_img.save(display_img_path)
                        except Exception as e:
                            display_img_path = img_path
                    formatted_problem = f'1. (本题满分12分) {problem_text}'
                    formatted_solution = f'**【详细解答与验证】**\n\n{solution_text}'
                    yield (console_html + '\n\n**全流水线执行完毕。**', gr.update(visible=True), formatted_problem, display_img_path, formatted_solution)
                    break
                elif 'ERROR' in item:
                    console_html += f"\n\n**系统异常**: {item['ERROR']}"
                    yield (console_html, gr.update(visible=False), '', None, '')
                    break
            else:
                console_html += item
                yield (console_html, gr.update(visible=False), '', None, '')
        except queue.Empty:
            console_html += '\n\n**⚠️ 后台任务超时无响应。**'
            yield (console_html, gr.update(visible=False), '', None, '')
            break
with gr.Blocks(title='GeoAgent', css=CUSTOM_CSS, theme=gr.themes.Base(), js="function() { document.body.classList.remove('dark'); }") as demo:
    with gr.Row(variant='panel'):
        kp_input = gr.Textbox(label='核心考点', placeholder='例: 抛物线与直线的相交弦长', value='抛物线与直线的相交弦长', scale=5)
        diff_dropdown = gr.Dropdown(label='难度级别', choices=['基础', '中等', '压轴'], value='中等', scale=2)
        submit_btn = gr.Button('启动智能命题引擎', variant='primary', scale=2)
    with gr.Row():
        console_output = gr.Markdown(label='系统执行流控制台', elem_id='console_area', show_label=True)
    with gr.Column(visible=False, elem_id='exam_paper') as exam_group:
        base_delimiters = [{'left': '$$', 'right': '$$', 'display': True}, {'left': '$', 'right': '$', 'display': False}]
        exam_problem = gr.Markdown(latex_delimiters=base_delimiters)
        exam_image = gr.Image(type='filepath', interactive=False, show_label=False, show_download_button=False, container=False)
        exam_solution = gr.Markdown(latex_delimiters=base_delimiters)
        save_btn = gr.Button('保存当前试题至本地', variant='secondary', size='sm')
    submit_btn.click(fn=lambda: gr.update(interactive=False), inputs=[], outputs=[submit_btn]).then(fn=generate_pipeline, inputs=[kp_input, diff_dropdown], outputs=[console_output, exam_group, exam_problem, exam_image, exam_solution]).then(fn=lambda: gr.update(interactive=True), inputs=[], outputs=[submit_btn])
    save_btn.click(fn=save_to_markdown, inputs=[exam_problem, exam_image, exam_solution], outputs=None)
    console_output.change(fn=None, js="\n        function() {\n            const el = document.querySelector('#console_area');\n            if (el) {\n                el.scrollTop = el.scrollHeight;\n            }\n        }\n        ")
if __name__ == '__main__':
    demo.queue().launch(server_name='127.0.0.1', server_port=7860, share=False, show_api=False)