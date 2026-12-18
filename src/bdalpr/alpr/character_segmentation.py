"""Conservative plate-character region proposal using image morphology.

This is a classical connected-component proposal stage, not a trained character
detector. It reports uncertain/empty layouts for review and never claims Bangla
glyph segmentation accuracy.
"""
from __future__ import annotations

import io
from dataclasses import dataclass
from typing import Sequence

from PIL import Image, ImageFilter, ImageOps


class CharacterProposalError(ValueError):
    """Raised for malformed plate crops or unsafe segmentation parameters."""


@dataclass(frozen=True, slots=True)
class CharacterRegion:
    x: int
    y: int
    width: int
    height: int
    relative_x: float
    relative_y: float
    relative_width: float
    relative_height: float
    crop_png: bytes

    def as_dict(self) -> dict[str, int | float]:
        return {
            "x": self.x, "y": self.y, "width": self.width, "height": self.height,
            "relative_x": self.relative_x, "relative_y": self.relative_y,
            "relative_width": self.relative_width, "relative_height": self.relative_height,
        }


@dataclass(frozen=True, slots=True)
class CharacterProposalReport:
    regions: tuple[CharacterRegion, ...]
    image_width: int
    image_height: int
    threshold: int
    status: str
    method: str = "pillow_connected_components_v1"
    learned_detector: bool = False


def propose_character_regions(
    plate_crop: bytes,
    *,
    threshold: int = 150,
    minimum_component_area: int = 12,
    minimum_component_height_ratio: float = 0.18,
    maximum_component_width_ratio: float = 0.45,
    padding_pixels: int = 2,
    max_bytes: int = 16 * 1024 * 1024,
    max_pixels: int = 8_000_000,
) -> CharacterProposalReport:
    """Return ordered foreground components with crop images and normalized geometry."""
    if not 0 <= threshold <= 255 or minimum_component_area < 1 or padding_pixels < 0:
        raise CharacterProposalError("Segmentation parameters are invalid.")
    if not 0 < minimum_component_height_ratio <= 1 or not 0 < maximum_component_width_ratio <= 1:
        raise CharacterProposalError("Component ratios must be between 0 and 1.")
    if not isinstance(plate_crop, bytes) or not plate_crop or len(plate_crop) > max_bytes:
        raise CharacterProposalError("Plate crop is empty or exceeds the byte limit.")
    try:
        with Image.open(io.BytesIO(plate_crop)) as source:
            source.verify()
        with Image.open(io.BytesIO(plate_crop)) as source:
            if source.width * source.height > max_pixels:
                raise CharacterProposalError("Plate crop exceeds the pixel limit.")
            source.load()
            image = source.convert("L")
    except CharacterProposalError:
        raise
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise CharacterProposalError("Plate crop is not a valid image.") from exc

    width, height = image.size
    if width < 16 or height < 8:
        raise CharacterProposalError("Plate crop is too small for character proposals.")
    # Adaptive local contrast, followed by user-configurable threshold.
    enhanced = ImageOps.autocontrast(image)
    binary = enhanced.point(lambda value: 255 if value < threshold else 0)
    binary = binary.filter(ImageFilter.MaxFilter(3))
    pixels = binary.load()
    visited = bytearray(width * height)
    components: list[tuple[int, int, int, int, int]] = []
    for y in range(height):
        for x in range(width):
            offset = y * width + x
            if visited[offset] or pixels[x, y] == 0:
                continue
            stack = [(x, y)]
            visited[offset] = 1
            min_x = max_x = x
            min_y = max_y = y
            area = 0
            while stack:
                cx, cy = stack.pop()
                area += 1
                min_x, max_x = min(min_x, cx), max(max_x, cx)
                min_y, max_y = min(min_y, cy), max(max_y, cy)
                for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
                    if 0 <= nx < width and 0 <= ny < height:
                        no = ny * width + nx
                        if not visited[no] and pixels[nx, ny] != 0:
                            visited[no] = 1
                            stack.append((nx, ny))
            box_width, box_height = max_x - min_x + 1, max_y - min_y + 1
            if (area >= minimum_component_area
                    and box_height >= height * minimum_component_height_ratio
                    and box_width <= width * maximum_component_width_ratio):
                components.append((min_x, min_y, box_width, box_height, area))
    components.sort(key=lambda item: (item[0], item[1]))
    regions: list[CharacterRegion] = []
    for x, y, box_width, box_height, _ in components:
        left, top = max(0, x - padding_pixels), max(0, y - padding_pixels)
        right, bottom = min(width, x + box_width + padding_pixels), min(height, y + box_height + padding_pixels)
        output = io.BytesIO()
        image.crop((left, top, right, bottom)).save(output, format="PNG")
        regions.append(CharacterRegion(
            left, top, right - left, bottom - top,
            left / width, top / height, (right - left) / width, (bottom - top) / height,
            output.getvalue(),
        ))
    status = "proposals_available" if regions else "review_required_no_components"
    return CharacterProposalReport(tuple(regions), width, height, threshold, status)
