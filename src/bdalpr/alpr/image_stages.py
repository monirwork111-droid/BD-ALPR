"""Deterministic image-quality and conservative enhancement stages.

These are image-processing baselines, not trained AI models. They preserve the
source image and emit measurable evidence; callers must label their model status
accordingly and route uncertain images to review.
"""
from __future__ import annotations

from pathlib import Path
from time import perf_counter
from typing import Any

from PIL import Image, ImageEnhance, ImageFilter, ImageStat

from bdalpr.pipeline.contracts import (
    PipelineContext,
    StageDefinition,
    StageResult,
    StageStatus,
)

BASELINE_VERSION = "pillow-baseline-1.0"


def _image_path(context: PipelineContext) -> Path:
    value = context.metadata.get("image_path")
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Pipeline metadata must provide image_path for image-processing stages.")
    path = Path(value).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Input image does not exist: {path}")
    return path


def create_image_quality_handler() -> Any:
    """Measure dimensions, blur proxy, contrast and clipped highlights/shadows."""
    def handle(stage: StageDefinition, context: PipelineContext, previous: dict[str, StageResult]) -> StageResult:
        started = perf_counter()
        path = _image_path(context)
        with Image.open(path) as source:
            image = source.convert("RGB")
            width, height = image.size
            gray = image.convert("L")
            stat = ImageStat.Stat(gray)
            mean, stddev = stat.mean[0], stat.stddev[0]
            histogram = gray.histogram()
            total = max(1, width * height)
            dark = sum(histogram[:8]) / total
            bright = sum(histogram[248:]) / total
            edges = gray.filter(ImageFilter.FIND_EDGES)
            edge_mean = ImageStat.Stat(edges).mean[0]
        # Heuristic scores are quality indicators, not calibrated probabilities.
        resolution_score = min(1.0, (width * height) / (1280 * 720))
        contrast_score = min(1.0, stddev / 64.0)
        blur_score = min(1.0, edge_mean / 32.0)
        exposure_score = max(0.0, 1.0 - dark - bright)
        quality_score = max(0.0, min(1.0, 0.30 * resolution_score + 0.25 * contrast_score + 0.25 * blur_score + 0.20 * exposure_score))
        warnings = []
        if min(width, height) < 160:
            warnings.append("low_resolution")
        if blur_score < 0.15:
            warnings.append("possible_blur")
        if dark > 0.20:
            warnings.append("underexposed")
        if bright > 0.20:
            warnings.append("overexposed")
        return StageResult(
            stage_key=stage.key,
            status=StageStatus.REVIEW_REQUIRED if warnings or quality_score < 0.70 else StageStatus.COMPLETED,
            input_ref=context.asset_ref,
            output_ref=str(path),
            quality=quality_score,
            model_version=BASELINE_VERSION,
            processing_ms=max(0, round((perf_counter() - started) * 1000)),
            metrics={"width": width, "height": height, "resolution_score": resolution_score,
                     "contrast_score": contrast_score, "blur_proxy_score": blur_score,
                     "exposure_score": exposure_score, "quality_score": quality_score,
                     "dark_pixel_ratio": dark, "bright_pixel_ratio": bright},
            data={"method": "deterministic_pillow_heuristics", "calibrated": False,
                  "input_image_path": str(path), "warnings": ";".join(warnings)},
            warnings=tuple(warnings),
        )
    return handle


def create_image_enhancement_handler(output_dir: str | Path) -> Any:
    """Produce a non-destructive enhanced copy; never synthesize character content."""
    target_dir = Path(output_dir).expanduser().resolve()
    def handle(stage: StageDefinition, context: PipelineContext, previous: dict[str, StageResult]) -> StageResult:
        started = perf_counter()
        path = _image_path(context)
        target_dir.mkdir(parents=True, exist_ok=True)
        output = target_dir / f"{path.stem}.enhanced.png"
        with Image.open(path) as source:
            image = source.convert("RGB")
            # Mild contrast/sharpness only. Keep untouched original alongside result.
            enhanced = ImageEnhance.Contrast(image).enhance(1.12)
            enhanced = ImageEnhance.Sharpness(enhanced).enhance(1.15)
            enhanced.save(output, format="PNG", optimize=True)
            width, height = image.size
        return StageResult(
            stage_key=stage.key,
            status=StageStatus.COMPLETED,
            input_ref=context.asset_ref,
            output_ref=str(output),
            quality=None,
            model_version=BASELINE_VERSION,
            processing_ms=max(0, round((perf_counter() - started) * 1000)),
            metrics={"width": width, "height": height, "contrast_factor": 1.12,
                     "sharpness_factor": 1.15},
            data={"method": "conservative_pillow_enhancement", "is_trained_ai": False,
                  "original_image_path": str(path), "enhanced_image_path": str(output),
                  "preserves_original": True, "character_content_synthesized": False},
            warnings=("baseline enhancement only; inspect against original before OCR",),
        )
    return handle
