"""Validated, normalized stage-visualization payloads and safe image overlays.

Coordinates are normalized to the referenced image (0..1), so overlays remain
correct when previews are resized. This module never invents detections: callers
must supply stage-produced evidence and a registered image asset reference.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from math import isfinite
from typing import Any
from uuid import UUID


class VisualizationValidationError(ValueError):
    """Raised when stage visualization evidence is malformed or unsafe."""


def _unit(value: Any, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise VisualizationValidationError(f"{field} must be a number between 0 and 1.")
    result = float(value)
    if not isfinite(result) or not 0.0 <= result <= 1.0:
        raise VisualizationValidationError(f"{field} must be a finite number between 0 and 1.")
    return result


def _label(value: Any, field: str = "label") -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 128:
        raise VisualizationValidationError(f"{field} must be a non-empty string of at most 128 characters.")
    return value.strip()


@dataclass(frozen=True, slots=True)
class StageVisualization:
    """Immutable schema-v1 evidence for one completed/reviewable pipeline stage."""

    image_asset_id: str
    image_sha256: str
    boxes: tuple[dict[str, Any], ...] = ()
    polygons: tuple[dict[str, Any], ...] = ()
    keypoints: tuple[dict[str, Any], ...] = ()

    @classmethod
    def from_mapping(cls, payload: Mapping[str, Any]) -> "StageVisualization":
        if not isinstance(payload, Mapping):
            raise VisualizationValidationError("visualization must be an object.")
        if payload.get("schema_version") != 1:
            raise VisualizationValidationError("Unsupported visualization schema_version.")
        if payload.get("coordinate_space") != "normalized":
            raise VisualizationValidationError("coordinate_space must be 'normalized'.")
        asset_id = payload.get("image_asset_id")
        digest = payload.get("image_sha256")
        if not isinstance(asset_id, str):
            raise VisualizationValidationError("image_asset_id must be a UUID reference to a registered image asset.")
        try:
            asset_id = str(UUID(asset_id))
        except ValueError as exc:
            raise VisualizationValidationError(
                "image_asset_id must be a UUID reference to a registered image asset."
            ) from exc
        if not isinstance(digest, str) or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise VisualizationValidationError("image_sha256 must be a lowercase SHA-256 digest.")

        raw_boxes = payload.get("boxes", [])
        raw_polygons = payload.get("polygons", [])
        raw_keypoints = payload.get("keypoints", [])
        for name, items in (("boxes", raw_boxes), ("polygons", raw_polygons), ("keypoints", raw_keypoints)):
            if not isinstance(items, Sequence) or isinstance(items, (str, bytes)) or len(items) > 500:
                raise VisualizationValidationError(f"{name} must be a list containing at most 500 items.")

        boxes: list[dict[str, Any]] = []
        for item in raw_boxes:
            if not isinstance(item, Mapping):
                raise VisualizationValidationError("Each box must be an object.")
            x, y = _unit(item.get("x"), "box.x"), _unit(item.get("y"), "box.y")
            width, height = _unit(item.get("width"), "box.width"), _unit(item.get("height"), "box.height")
            if width <= 0 or height <= 0 or x + width > 1 or y + height > 1:
                raise VisualizationValidationError("Bounding boxes must have positive size and remain inside the image.")
            box = {"label": _label(item.get("label")), "x": x, "y": y, "width": width, "height": height}
            if "confidence" in item:
                box["confidence"] = _unit(item["confidence"], "box.confidence")
            boxes.append(box)

        polygons: list[dict[str, Any]] = []
        for item in raw_polygons:
            if not isinstance(item, Mapping):
                raise VisualizationValidationError("Each polygon must be an object.")
            points = item.get("points")
            if not isinstance(points, Sequence) or isinstance(points, (str, bytes)) or not 3 <= len(points) <= 200:
                raise VisualizationValidationError("A polygon must contain 3 to 200 points.")
            normalized = [{"x": _unit(p.get("x"), "point.x"), "y": _unit(p.get("y"), "point.y")} for p in points if isinstance(p, Mapping)]
            if len(normalized) != len(points):
                raise VisualizationValidationError("Each polygon point must be an object.")
            polygons.append({"label": _label(item.get("label")), "points": normalized})

        keypoints: list[dict[str, Any]] = []
        for item in raw_keypoints:
            if not isinstance(item, Mapping):
                raise VisualizationValidationError("Each keypoint must be an object.")
            keypoints.append({
                "label": _label(item.get("label")),
                "x": _unit(item.get("x"), "keypoint.x"),
                "y": _unit(item.get("y"), "keypoint.y"),
            })
        return cls(asset_id, digest, tuple(boxes), tuple(polygons), tuple(keypoints))

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": 1,
            "coordinate_space": "normalized",
            "image_asset_id": self.image_asset_id,
            "image_sha256": self.image_sha256,
            "boxes": [dict(item) for item in self.boxes],
            "polygons": [dict(item) for item in self.polygons],
            "keypoints": [dict(item) for item in self.keypoints],
        }


def render_stage_overlay(
    image: Any, visualization: StageVisualization, *, image_sha256: str
) -> Any:
    """Return a copy with overlays after matching the fetched asset hash to evidence."""
    try:
        from PIL import Image, ImageDraw
    except ImportError as exc:
        raise RuntimeError("Pillow is required to render stage overlays.") from exc
    if not isinstance(image, Image.Image):
        raise TypeError("image must be a Pillow Image.")
    if image_sha256 != visualization.image_sha256:
        raise VisualizationValidationError("Preview image SHA-256 does not match stage evidence.")
    base = image.convert("RGB").copy()
    width, height = base.size
    if width <= 0 or height <= 0:
        raise VisualizationValidationError("Preview image dimensions must be positive.")
    draw = ImageDraw.Draw(base)
    for box in visualization.boxes:
        left, top = round(box["x"] * width), round(box["y"] * height)
        right = round((box["x"] + box["width"]) * width)
        bottom = round((box["y"] + box["height"]) * height)
        draw.rectangle((left, top, right, bottom), outline=(255, 64, 64), width=max(2, width // 500))
        draw.text((left, max(0, top - 14)), box["label"], fill=(255, 64, 64))
    for polygon in visualization.polygons:
        points = [(round(p["x"] * width), round(p["y"] * height)) for p in polygon["points"]]
        draw.line(points + [points[0]], fill=(64, 220, 120), width=max(2, width // 500))
    for point in visualization.keypoints:
        x, y = round(point["x"] * width), round(point["y"] * height)
        radius = max(3, width // 200)
        draw.ellipse((x-radius, y-radius, x+radius, y+radius), fill=(255, 220, 40))
        draw.text((x + radius + 2, y), point["label"], fill=(255, 220, 40))
    return base


def validate_stage_visualization(data: Mapping[str, Any], status: str) -> StageVisualization | None:
    """Validate optional visualization data and reject evidence on non-result stages."""
    payload = data.get("visualization")
    if payload is None:
        return None
    if status not in {"completed", "review_required"}:
        raise VisualizationValidationError("Only completed or review_required stages may contain visual evidence.")
    return StageVisualization.from_mapping(payload)
