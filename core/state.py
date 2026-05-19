import operator
from typing import TypedDict, Annotated, List, Dict, Any, Optional
from models.domain_models import GeometryParameters, VerificationResult, VisualizationResult

class ProblemState(TypedDict):
    knowledge_point: str
    difficulty: str
    strategy_route: str
    current_phase: str
    draft_problem_text: str
    draft_solution_text: str
    geometry_parameters: Optional[GeometryParameters]
    verification_attempts: int
    verification_result: Optional[VerificationResult]
    verification_history: Annotated[List[str], operator.add]
    plot_code: str
    visualization_attempts: int
    visualization_result: Optional[VisualizationResult]
    visualization_history: Annotated[List[str], operator.add]
    final_output_markdown: str
    metadata: Dict[str, Any]