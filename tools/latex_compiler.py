import os
import time
import shutil
import logging
import subprocess
import uuid
from typing import Optional, List
from pydantic import BaseModel, Field
from core.config import settings
logger = logging.getLogger(__name__)

class LatexCompilationResult(BaseModel):
    success: bool = Field(..., description='是否编译成功且生成了 pdf')
    pdf_path: Optional[str] = Field(None, description='生成的 PDF 文件路径')
    compile_log: str = Field(..., description='完整的编译报错/输出日志')
    execution_time_sec: float = Field(..., description='耗时')

class LatexCompiler:

    def __init__(self, workspace_dir: Optional[str]=None):
        self.workspace = workspace_dir or os.path.join(settings.WORKSPACE_DIR, 'temp_latex')
        os.makedirs(self.workspace, exist_ok=True)

    def compile_tikz_to_pdf(self, latex_code: str, timeout: int=20, cleanup_aux: bool=True, **kwargs) -> LatexCompilationResult:
        compiler = kwargs.get('compiler', 'pdflatex')
        job_id = f'tikz_{uuid.uuid4().hex[:8]}'
        tex_path = os.path.join(self.workspace, f'{job_id}.tex')
        pdf_path = os.path.join(self.workspace, f'{job_id}.pdf')
        try:
            with open(tex_path, 'w', encoding='utf-8') as f:
                f.write(latex_code)
            start_time = time.time()
            cmd = [compiler, '-interaction=nonstopmode', '-halt-on-error', f'-output-directory={self.workspace}', tex_path]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
            execution_time = round(time.time() - start_time, 3)
            success = result.returncode == 0 and os.path.exists(pdf_path)
            if cleanup_aux:
                self._cleanup_aux_files(self.workspace, job_id)
            return LatexCompilationResult(success=success, pdf_path=pdf_path if success else None, compile_log=result.stdout + '\n' + result.stderr, execution_time_sec=execution_time)
        except subprocess.TimeoutExpired as e:
            logger.error(f'[LatexCompiler] 编译超时 ({timeout}s)')
            return LatexCompilationResult(success=False, pdf_path=None, compile_log=f'Compilation Timeout after {timeout}s.\n' + (e.stdout.decode() if e.stdout else ''), execution_time_sec=float(timeout))
        except Exception as e:
            logger.error(f'[LatexCompiler] 系统错误: {str(e)}')
            return LatexCompilationResult(success=False, pdf_path=None, compile_log=f'System Error: {str(e)}', execution_time_sec=0.0)

    def convert_pdf_to_png(self, pdf_path: str, output_png_path: str, dpi: int=300) -> bool:
        if not os.path.exists(pdf_path):
            return False
        try:
            cmd = ['pdftocairo', '-png', '-r', str(dpi), '-singlefile', pdf_path, output_png_path.replace('.png', '')]
            subprocess.run(cmd, check=True, capture_output=True)
            return True
        except Exception as e:
            logger.warning(f'[LatexCompiler] PDF 转 PNG 失败 (确保系统安装了 poppler-utils): {str(e)}')
            return False

    def _cleanup_aux_files(self, directory: str, job_id: str):
        exts_to_remove = ['.aux', '.log', '.out', '.fls', '.fdb_latexmk']
        for ext in exts_to_remove:
            file_path = os.path.join(directory, f'{job_id}{ext}')
            if os.path.exists(file_path):
                try:
                    os.remove(file_path)
                except:
                    pass