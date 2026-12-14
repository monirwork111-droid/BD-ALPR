"""Inspectable orchestration contracts for the 14-stage BD-ALPR pipeline."""

from bdalpr.pipeline.contracts import (
    PipelineContext,
    PipelineReport,
    StageDefinition,
    StageResult,
    StageStatus,
)
from bdalpr.pipeline.visualization import (
    StageVisualization,
    VisualizationValidationError,
    render_stage_overlay,
    validate_stage_visualization,
)
from bdalpr.pipeline.registry import (
    DEFAULT_STAGES,
    PipelineRunner,
    StageRegistry,
    build_default_registry,
    create_bangladesh_plate_validation_handler,
)

__all__ = [
    "DEFAULT_STAGES",
    "PipelineContext",
    "PipelineReport",
    "PipelineRunner",
    "StageDefinition",
    "StageRegistry",
    "StageResult",
    "StageStatus",
    "StageVisualization",
    "VisualizationValidationError",
    "build_default_registry",
    "create_bangladesh_plate_validation_handler",
    "render_stage_overlay",
    "validate_stage_visualization",
]
