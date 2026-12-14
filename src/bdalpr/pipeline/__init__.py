"""Inspectable orchestration contracts for the 14-stage BD-ALPR pipeline."""

from bdalpr.pipeline.contracts import (
    PipelineContext,
    PipelineReport,
    StageDefinition,
    StageResult,
    StageStatus,
)
from bdalpr.pipeline.registry import (
    DEFAULT_STAGES,
    PipelineRunner,
    StageRegistry,
    build_default_registry,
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
    "build_default_registry",
]
