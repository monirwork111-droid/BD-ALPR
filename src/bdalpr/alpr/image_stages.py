"""Deterministic image quality, conservative enhancement and plate rectification primitives.

These are classical image-processing utilities, not trained AI models. They preserve
source bytes, expose all transforms and never claim calibrated recognition accuracy.
"""
from __future__ import annotations

import hashlib
import io
import math
from dataclasses import dataclass
from typing import Sequence

from PIL import Image, ImageEnhance, ImageFilter, ImageOps


class ImageStageError(ValueError):
    """Input image or geometry is invalid or exceeds a configured safety limit."""


@dataclass(frozen=True, slots=True)
class ImageQualityReport:
    width: int
    height: int
    mean_luminance: float
    luminance_stddev: float
    sharpness_variance: float
    quality_score: float
    usable: bool
    issues: tuple[str, ...]

    def as_dict(self) -> dict[str, object]:
        return {
            "width": self.width,
            "height": self.height,
            "mean_luminance": self.mean_luminance,
            "luminance_stddev": self.luminance_stddev,
            "sharpness_variance": self.sharpness_variance,
            "quality_score": self.quality_score,
            "usable": self.usable,
            "issues": list(self.issues),
            "method": "pillow_classical_heuristics_v1",
            "calibrated": False,
        }


@dataclass(frozen=True, slots=True)
class ImageDerivative:
    image_bytes: bytes
    source_sha256: str
    output_sha256: str
    method: str
    parameters: dict[str, float | int | str | bool]

    def as_dict(self) -> dict[str, object]:
        return {
            "source_sha256": self.source_sha256,
            "output_sha256": self.output_sha256,
            "method": self.method,
            "parameters": self.parameters,
            "preserves_original": True,
        }


def _decode_image(image_bytes: bytes, *, max_bytes: int, max_pixels: int) -> Image.Image:
    if not isinstance(image_bytes, bytes) or not image_bytes:
        raise ImageStageError("Image input must be non-empty bytes.")
    if len(image_bytes) > max_bytes:
        raise ImageStageError("Image input exceeds the configured byte limit.")
    try:
        with Image.open(io.BytesIO(image_bytes)) as source:
            source.verify()
        with Image.open(io.BytesIO(image_bytes)) as source:
            if source.width < 1 or source.height < 1 or source.width * source.height > max_pixels:
                raise ImageStageError("Image dimensions are invalid or exceed the pixel limit.")
            source.load()
            return source.convert("RGB")
    except ImageStageError:
        raise
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise ImageStageError("Image could not be safely decoded.") from exc


def assess_image_quality(
    image_bytes: bytes,
    *,
    max_bytes: int = 64 * 1024 * 1024,
    max_pixels: int = 40_000_000,
    minimum_width: int = 160,
    minimum_height: int = 48,
) -> ImageQualityReport:
    """Calculate uncalibrated blur/brightness/contrast heuristics for review guidance."""
    image = _decode_image(image_bytes, max_bytes=max_bytes, max_pixels=max_pixels)
    gray = ImageOps.grayscale(image)
    # Downsample to bound CPU cost while preserving broad image statistics.
    gray.thumbnail((512, 512))
    pixels = list(gray.getdata())
    count = max(1, len(pixels))
    mean = sum(pixels) / count
    variance = sum((value - mean) ** 2 for value in pixels) / count
    stddev = math.sqrt(variance)
    edges = gray.filter(ImageFilter.FIND_EDGES)
    edge_values = list(edges.getdata())
    edge_mean = sum(edge_values) / max(1, len(edge_values))
    sharpness = sum((value - edge_mean) ** 2 for value in edge_values) / max(1, len(edge_values))

    issues: list[str] = []
    if image.width < minimum_width or image.height < minimum_height:
        issues.append("low_resolution")
    if mean < 35:
        issues.append("underexposed")
    elif mean > 220:
        issues.append("overexposed")
    if stddev < 22:
        issues.append("low_contrast")
    if sharpness < 90:
        issues.append("possible_blur")

    # Heuristic 0..1 quality index; explicitly not a calibrated probability.
    resolution_score = min(1.0, (image.width * image.height) / (minimum_width * minimum_height * 8))
    brightness_score = max(0.0, 1.0 - abs(mean - 128.0) / 128.0)
    contrast_score = min(1.0, stddev / 64.0)
    sharpness_score = min(1.0, sharpness / 900.0)
    score = max(0.0, min(1.0, 0.25 * resolution_score + 0.25 * brightness_score
                              + 0.25 * contrast_score + 0.25 * sharpness_score))
    return ImageQualityReport(
        width=image.width,
        height=image.height,
        mean_luminance=round(mean, 3),
        luminance_stddev=round(stddev, 3),
        sharpness_variance=round(sharpness, 3),
        quality_score=round(score, 4),
        usable=not issues,
        issues=tuple(issues),
    )


def enhance_plate_image(
    image_bytes: bytes,
    *,
    contrast: float = 1.15,
    sharpness: float = 1.2,
    max_bytes: int = 64 * 1024 * 1024,
    max_pixels: int = 40_000_000,
) -> ImageDerivative:
    """Create a separate contrast/sharpness derivative; never overwrites source."""
    if not 0.75 <= contrast <= 1.8 or not 0.75 <= sharpness <= 2.0:
        raise ImageStageError("Enhancement factors are outside conservative allowed bounds.")
    image = _decode_image(image_bytes, max_bytes=max_bytes, max_pixels=max_pixels)
    result = ImageOps.autocontrast(image, cutoff=1)
    result = ImageEnhance.Contrast(result).enhance(contrast)
    result = ImageEnhance.Sharpness(result).enhance(sharpness)
    output = io.BytesIO()
    result.save(output, format="PNG", optimize=False)
    derivative = output.getvalue()
    return ImageDerivative(
        image_bytes=derivative,
        source_sha256=hashlib.sha256(image_bytes).hexdigest(),
        output_sha256=hashlib.sha256(derivative).hexdigest(),
        method="pillow_autocontrast_contrast_sharpness_v1",
        parameters={"contrast": contrast, "sharpness": sharpness, "format": "PNG"},
    )


def rectify_plate_image(
    image_bytes: bytes,
    corners: Sequence[Sequence[float]],
    *,
    output_width: int = 640,
    output_height: int = 160,
    max_bytes: int = 64 * 1024 * 1024,
    max_pixels: int = 40_000_000,
) -> ImageDerivative:
    """Rectify four normalized ordered corners using Pillow perspective transform.

    Corner order is top-left, top-right, bottom-right, bottom-left. Geometry is
    checked strictly; corner detection itself is intentionally not fabricated.
    """
    if len(corners) != 4 or any(len(point) != 2 for point in corners):
        raise ImageStageError("Exactly four (x,y) corners are required.")
    points: list[tuple[float, float]] = []
    for point in corners:
        x, y = point
        if isinstance(x, bool) or isinstance(y, bool) or not math.isfinite(x) or not math.isfinite(y):
            raise ImageStageError("Corner coordinates must be finite numbers.")
        if not 0.0 <= x <= 1.0 or not 0.0 <= y <= 1.0:
            raise ImageStageError("Corner coordinates must be normalized to 0..1.")
        points.append((x, y))
    if output_width < 32 or output_height < 16 or output_width * output_height > 4_000_000:
        raise ImageStageError("Rectified output dimensions are invalid or exceed the pixel limit.")
    image = _decode_image(image_bytes, max_bytes=max_bytes, max_pixels=max_pixels)
    px = [(x * (image.width - 1), y * (image.height - 1)) for x, y in points]
    tl, tr, br, bl = px
    top = math.dist(tl, tr)
    bottom = math.dist(bl, br)
    left = math.dist(tl, bl)
    right = math.dist(tr, br)
    if min(top, bottom, left, right) < 2 or top + bottom < left + right:
        raise ImageStageError("Corner geometry is degenerate or not plate-like.")
    # Pillow expects destination-to-source mapping for its perspective transform.
    dst = [(0, 0), (output_width - 1, 0), (output_width - 1, output_height - 1), (0, output_height - 1)]
    matrix = _perspective_coefficients(dst, px)
    result = image.transform((output_width, output_height), Image.Transform.PERSPECTIVE,
                             matrix, resample=Image.Resampling.BICUBIC)
    output = io.BytesIO()
    result.save(output, format="PNG", optimize=False)
    derivative = output.getvalue()
    return ImageDerivative(
        image_bytes=derivative,
        source_sha256=hashlib.sha256(image_bytes).hexdigest(),
        output_sha256=hashlib.sha256(derivative).hexdigest(),
        method="pillow_perspective_rectification_v1",
        parameters={"width": output_width, "height": output_height, "corner_order": "tl,tr,br,bl"},
    )


def _perspective_coefficients(destination: Sequence[tuple[float, float]],
                              source: Sequence[tuple[float, float]]) -> tuple[float, ...]:
    """Solve the eight-parameter projective map with stable Gaussian elimination."""
    rows: list[list[float]] = []
    for (x, y), (u, v) in zip(destination, source, strict=True):
        rows.append([x, y, 1, 0, 0, 0, -u * x, -u * y, u])
        rows.append([0, 0, 0, x, y, 1, -v * x, -v * y, v])
    for col in range(8):
        pivot = max(range(col, 8), key=lambda row: abs(rows[row][col]))
        if abs(rows[pivot][col]) < 1e-10:
            raise ImageStageError("Corner geometry cannot define a perspective transform.")
        rows[col], rows[pivot] = rows[pivot], rows[col]
        divisor = rows[col][col]
        rows[col] = [value / divisor for value in rows[col]]
        for row in range(8):
            if row == col:
                continue
            factor = rows[row][col]
            rows[row] = [value - factor * pivot_value
                         for value, pivot_value in zip(rows[row], rows[col], strict=True)]
    return tuple(rows[index][8] for index in range(8))
