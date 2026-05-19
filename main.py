import os
import sys
import json
import logging
import argparse
import uvicorn
from typing import Dict, Any
from core.config import settings
from core.graph_builder import WorkflowManager

def setup_logger(debug_mode: bool):
    log_level = logging.DEBUG if debug_mode else logging.INFO
    logging.root.handlers = []
    logging.basicConfig(level=log_level, format='%(asctime)s [%(levelname)s] %(name)s: %(message)s', datefmt='%Y-%m-%d %H:%M:%S', handlers=[logging.StreamHandler(sys.stdout)])

def run_server(host: str, port: int, reload: bool):
    logger = logging.getLogger('System')
    logger.info(f'🚀 正在启动 GeoAgent-Pro Web Server... (Host: {host}, Port: {port})')
    uvicorn.run('api.server:app', host=host, port=port, reload=reload, log_level='info')

def run_cli_single_task(knowledge_point: str, difficulty: str, extra_kwargs: str):
    logger = logging.getLogger('CLI')
    extra_metadata: Dict[str, Any] = {}
    if extra_kwargs and extra_kwargs.strip() != '{}':
        try:
            extra_metadata = json.loads(extra_kwargs)
            logger.info(f'装载额外运行参数: {extra_metadata}')
        except Exception as e:
            logger.error(f'解析 extra_kwargs JSON 失败: {e}，将使用空字典。')
    logger.info(f'▶️ 启动单次出题任务 | 考点: {knowledge_point} | 难度: {difficulty}')
    try:
        manager = WorkflowManager()
        final_state = manager.run(knowledge_point=knowledge_point, difficulty=difficulty, extra_metadata=extra_metadata)
        logger.info('\n' + '=' * 50)
        logger.info('✅ 生成任务圆满完成！')
        logger.info('=' * 50)
        output_file = os.path.join(settings.WORKSPACE_DIR, 'final_exam_output.md')
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(f'# {knowledge_point} - 综合测试题 ({difficulty})\n\n')
            f.write('## 题干\n')
            f.write(final_state.get('draft_problem_text', '生成失败') + '\n\n')
            f.write('## 严谨解析\n')
            f.write(final_state.get('draft_solution_text', '生成失败') + '\n\n')
            v_result = final_state.get('visualization_result')
            if v_result and v_result.is_compiled:
                f.write(f'## 配图\n![Generated Plot]({v_result.image_path})\n\n')
            else:
                f.write('## 配图\n*绘图因多次编译失败被降级或取消*\n\n')
        logger.info(f'📄 试卷及配图路径已保存至: {output_file}')
    except Exception as e:
        logger.error(f'❌ 命令行执行发生致命错误: {str(e)}', exc_info=True)

def run_interactive_mode():
    logger = logging.getLogger('Interactive')
    print('\n' + '*' * 60)
    print('* 欢迎使用 GeoAgent-Pro 智能出题系统 (Interactive Mode) *')
    print("* 输入 'exit' 或 'quit' 退出系统                           *")
    print('*' * 60 + '\n')
    manager = WorkflowManager()
    while True:
        try:
            kp = input('\n👉 请输入考点 (例: 抛物线与直线的相交弦长): ').strip()
            if kp.lower() in ['exit', 'quit']:
                break
            if not kp:
                continue
            diff = input('👉 请输入难度 (simple/medium/hard) [默认 medium]: ').strip()
            if not diff:
                diff = 'medium'
            print(f'\n[System] 引擎已接收指令，正在为你调动多智能体进行出题与验证，请稍候...\n')
            final_state = manager.run(knowledge_point=kp, difficulty=diff)
            print('\n' + '=' * 20 + ' 最终生成结果 ' + '=' * 20)
            print(f"【策略模式】: {final_state.get('strategy_route')}")
            print(f"【验证重试次数】: {final_state.get('verification_attempts')} 次")
            print(f"【题干】:\n{final_state.get('draft_problem_text')}")
            v_result = final_state.get('visualization_result')
            if v_result and v_result.is_compiled:
                print(f'【配图路径】: {v_result.image_path}')
            else:
                print('【配图路径】: 渲染失败或已被降级')
            print('=' * 54 + '\n')
        except KeyboardInterrupt:
            print('\n[System] 收到中断信号，退出交互模式。')
            break
        except Exception as e:
            logger.error(f'执行出现异常: {e}')

def run_system_check():
    logger = logging.getLogger('SystemCheck')
    logger.info('🔍 开始执行系统环境自检...')
    status = True
    api_key = os.environ.get('DEEPSEEK_API_KEY', settings.LLM_API_KEY)
    if not api_key or api_key == 'your-api-key-here':
        logger.error('❌ 严重错误: 未配置有效的 DEEPSEEK_API_KEY')
        status = False
    else:
        logger.info('✔️ API Key 格式已确认')
    try:
        test_file = os.path.join(settings.WORKSPACE_DIR, '.test_write')
        with open(test_file, 'w') as f:
            f.write('ok')
        os.remove(test_file)
        logger.info('✔️ 沙盒 Workspace 读写权限正常')
    except Exception as e:
        logger.error(f'❌ 严重错误: 沙盒目录不可写! {e}')
        status = False
    import subprocess
    try:
        subprocess.run(['pdflatex', '-version'], capture_output=True, timeout=2)
        logger.info('✔️ 宿主机检测到 pdflatex 环境')
    except Exception:
        logger.warning('⚠️ 警告: 未在宿主机发现 pdflatex，若后续要求强行渲染 PDF 可能会失败 (Matplotlib 将不受影响)')
    if status:
        logger.info('🎉 自检全部通过！系统可安全启动。')
    else:
        logger.error('🛑 自检未通过，请检查日志修复配置。')
        sys.exit(1)

def main():
    parser = argparse.ArgumentParser(description='🎓 GeoAgent-Pro: 基于多智能体与神经符号的解析几何智能系统')
    parser.add_argument('--mode', type=str, choices=['server', 'cli', 'interactive', 'check'], default='interactive', help='运行模式：server(启动API接口), cli(单次执行), interactive(交互终端), check(环境自检)')
    parser.add_argument('--host', type=str, default='0.0.0.0', help='API 服务器 Host')
    parser.add_argument('--port', type=int, default=8000, help='API 服务器 Port')
    parser.add_argument('--reload', action='store_true', help='是否开启热重载 (开发阶段使用)')
    parser.add_argument('--kp', type=str, default='双曲线的渐近线方程', help='知识点 (供 CLI 模式使用)')
    parser.add_argument('--diff', type=str, default='medium', choices=['simple', 'medium', 'hard'], help='难度')
    parser.add_argument('--ext', type=str, default='{}', help='传入流水线的额外扩展 JSON 字典配置')
    parser.add_argument('--debug', action='store_true', help='强制开启 Debug 级别日志打印')
    args = parser.parse_args()
    is_debug = args.debug or settings.DEBUG_MODE
    setup_logger(is_debug)
    if args.mode == 'check':
        run_system_check()
    elif args.mode == 'cli':
        run_cli_single_task(args.kp, args.diff, args.ext)
    elif args.mode == 'interactive':
        run_interactive_mode()
    elif args.mode == 'server':
        run_server(args.host, args.port, args.reload)
if __name__ == '__main__':
    main()