"""Tests for ONNX CTC OCR adapter with an injected fake runtime session."""
from __future__ import annotations

import io
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image

from bdalpr.alpr.ocr.onnx_ctc import OcrModelConfig, OcrModelError, OnnxCtcOcr, _ctc_greedy_decode


class FakeSession:
    def __init__(self, logits):
        self.logits = logits
        self.input = SimpleNamespace(name="input")
        self.output = SimpleNamespace(name="output")
        self.feed = None

    def get_inputs(self):
        return [self.input]

    def get_outputs(self):
        return [self.output]

    def run(self, output_names, input_feed):
        self.feed = input_feed
        return [self.logits]


def _crop():
    stream = io.BytesIO()
    Image.new("L", (160, 48), 128).save(stream, "PNG")
    return stream.getvalue()


def test_ctc_decoder_collapses_repeats_and_blank_tokens():
    # indices: 0=blank, 1=ব, 2=১; repeated tokens separated by blank remain repeated
    logits = np.array([[0.1, 0.8, 0.1], [0.1, 0.8, 0.1],
                       [0.9, 0.05, 0.05], [0.1, 0.1, 0.8]])
    text, confidence, count = _ctc_greedy_decode(logits, ("", "ব", "১"), 0)
    assert text == "ব১"
    assert count == 2
    assert 0 < confidence <= 1


def test_onnx_ctc_ocr_preprocesses_image_and_returns_model_provenance(tmp_path):
    model = tmp_path / "fake.onnx"
    model.write_bytes(b"fixture-model")
    session = FakeSession(np.array([[[0.05, 0.9, 0.05], [0.05, 0.05, 0.9]]]))
    config = OcrModelConfig(128, 32, ("", "ঢ", "১"), 0, model_version="fixture-v1")
    result = OnnxCtcOcr(model, config, session).predict(_crop())
    assert result.text == "ঢ১"
    assert result.model_version == "fixture-v1"
    assert len(result.model_sha256) == 64
    assert session.feed["input"].shape == (1, 1, 32, 128)
    assert result.as_dict()["calibrated"] is False


def test_ocr_config_rejects_invalid_blank_index():
    with pytest.raises(OcrModelError):
        OcrModelConfig(128, 32, ("ঢ", "১"), 2)


def test_ctc_decoder_rejects_wrong_output_shape():
    with pytest.raises(OcrModelError):
        _ctc_greedy_decode(np.ones((4, 5)), ("", "a", "b"), 0)
