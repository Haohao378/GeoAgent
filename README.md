# GeoAgent: A Neuro-Symbolic Multi-Agent Framework for Analytic Geometry Generation

<p align="center">
  <a href="https://github.com/Haohao378/GeoAgent" title="GitHub">
    <img src="https://img.shields.io/badge/GitHub-GeoAgent-black?logo=github" alt="GitHub"/>
  </a>
  <a href="#" title="LangGraph">
    <img src="https://img.shields.io/badge/Framework-LangGraph-B31B1B?logo=langchain&logoColor=white" alt="LangGraph"/>
  </a>
  <a href="#" title="SymPy">
    <img src="https://img.shields.io/badge/Engine-SymPy-yellow?logo=python" alt="SymPy"/>
  </a>
  <a href="#" title="Gradio">
    <img src="https://img.shields.io/badge/UI-Gradio-red?logo=gradio" alt="Gradio"/>
  </a>
</p>

<p align="center">•
 <a href="#-introduction"> 📖 Introduction </a> •
 <a href="#-pipeline">✨ Pipeline </a> •
 <a href="#-setup">⚙️ Setup</a> •
 <a href="#-usage">⚡️ Usage</a> 
</p>
<p align="center" dir="auto"> •
 <a href="#-neuro-symbolic-verification">📈 Neuro-Symbolic Verification</a> •
 <a href="#-contact">📧 Contact</a> 
</p>

# 📖 Introduction
**GeoAgent** is an enterprise-grade, state-graph-driven multi-agent framework designed for the rigorous generation and cross-modal alignment of analytic geometry problems. It addresses the critical limitations of Large Language Models in formal domains: "mathematical hallucination" in symbolic deduction and "semantic drift" in text-to-image generation. 

By integrating a **Neuro-Symbolic Verification Sandbox** and a **Compiler-Feedback-Driven Visual Review Loop**, GeoAgent-Pro ensures that every generated problem is 100% mathematically solvable and visually consistent with publication-level exam standards.

# ✨ Pipeline

The core architecture of GeoAgent is modeled as a Directed Acyclic Graph (DAG) with five highly specialized phases, supporting sophisticated dynamic routing and self-debugging:

*   **Phase 1: Dynamic Strategy Routing**
    Evaluates problem complexity and dynamically injects "Compute & Tolerance Configs" to optimize LLM reasoning effort and sandbox retry limits.
*   **Phase 2: Cognitive Generation & Strong-Type Extraction**
    Generates educational content aligned with Bloom's Taxonomy and extracts absolutely strict mathematical constraints into Pydantic JSON schemas.
*   **Phase 3: Neuro-Symbolic Absolute Verification (SymCode-based)**
    *The core defense mechanism.* Translates JSON parameters into verifiable `SymPy` scripts executing within a secure sandbox. Any `AssertionError` triggers an automatic rollback to Phase 2 for parameter correction.
*   **Phase 4: Cross-Media Precise Rendering**
    Utilizes verified geometric parameters to generate strict Matplotlib code. Employs a self-debugging loop to resolve compilation errors and ensure physical image generation.
*   **Phase 5: Visual Multi-Modal Review**
    Activates Qwen-3.6-plus to perform pixel-level inspections of the rendered diagrams against the original JSON constraints, rejecting and correcting any spatial or aesthetic deviations.

# ⚙️ Setup

We recommend using `conda` to manage the environment to avoid dependency conflicts.

```bash
git clone https://github.com/Haohao378/GeoAgent.git
cd GeoAgent
conda create --name geoagent python==3.10
conda activate geoagent
pip install -r requirements.txt
```

### Environment Configuration
Create a `.env` file in the root directory and configure your API endpoints:

```env
# Core LLM settings (e.g., DeepSeek-R1)
LLM_API_KEY="sk-your-deepseek-api-key"
LLM_BASE_URL="https://api.deepseek.com"
MAIN_MODEL_NAME="deepseek-reasoner"

# VLM settings for Phase 5 (e.g., Qwen-3.6-plus)
VLM_API_KEY="sk-your-qwen-api-key"
VLM_BASE_URL="https://dashscope.aliyuncs.com/compatible-mode/v1"
VLM_MODEL_NAME="qwen-3.6-plus"
```

# ⚡️ Usage

GeoAgent provides a suite of execution modes to suit different deployment and evaluation scenarios.

### 1. Web UI Mode (Gradio Academic Console)
Launch the highly-polished, event-driven web interface. This mode streams the LLM's deep thinking process and features an interactive exam-paper renderer.

```bash
python main_gradio.py
```
*Navigate to `http://127.0.0.1:7860` in your browser.*

### 2. Interactive CLI Mode
Run the pipeline directly in the terminal for rapid testing and live debugging.

```bash
python main.py --mode interactive
```

### 3. Single-Task Batch Generation
Execute the pipeline for a specific knowledge point and difficulty, directly outputting the final Markdown exam file.

```bash
python main.py --mode cli --kp "抛物线与直线的相交弦长" --diff "hard"
```

### 4. System Health Check
Verify API connectivity, sandbox read/write permissions, and LaTeX compiler availability before full execution.

```bash
python main.py --mode check
```

# 📈 Neuro-Symbolic Verification Trajectory

Unlike traditional uncertainty-based LLM generators that exhibit open-loop hallucinations, GeoAgent guarantees solvability through **Execution-as-Verification**. 

Our framework introduces an asymmetric `3a + 3b` verification funnel:
1.  **Phase 3a (Sanity Check)**: Statically verifies topological boundaries (e.g., $\Delta > 0$).
2.  **Phase 3b (Blueprint Execution)**: For implicitly solvable problems (e.g., extreme values, specific angles), the `VerifierAgent` translates the LLM's solution text into a step-by-step executable `SymPy` script. By triggering physical assertions (`assert`) at each logical step within the sandbox, the system conducts a constructive proof of the problem's solvability, effectively catching "Right Answer, Wrong Reasoning" hallucinations.

# 📧 Contact
For academic inquiries, architectural discussions, or bug reports, please feel free to reach out.

**Author**: Shuhao Liu