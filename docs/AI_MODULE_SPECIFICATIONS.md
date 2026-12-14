# BD-ALPR — 14 Independent AI Modules

Each module must have its own dataset/configuration, model and version, training/evaluation history, API contract, confidence/quality output, timing, logs, and human-correction route.

1. Vehicle Detection AI — detect vehicle instances; candidate YOLO family.
2. Vehicle Tracking AI — associate detections across frames; candidate ByteTrack.
3. Plate Detection AI — locate plates; evaluate axis-aligned and oriented-box approaches.
4. Plate Corner Detection AI — predict plate corner keypoints.
5. Plate Rectification — perspective transform using validated corners; retain source and transformed image.
6. Image Quality AI — assess blur, glare, noise, resolution, and visibility.
7. Image Enhancement AI — selective enhancement; never hallucinate or silently alter character evidence.
8. Character Detection AI — locate individual plate characters.
9. Bangla OCR AI — recognize Bangla glyphs; candidate SVTRv2.
10. Digit OCR AI — recognize digits; evaluate CRNN/SVTRv2.
11. OCR Fusion AI — align and combine OCR hypotheses with provenance.
12. Bangladesh Plate Validation AI — parse registration area, district/metro designation, vehicle class, series, and number; preserve historical/exception formats.
13. Temporal Recognition AI — select useful frames and fuse repeated observations.
14. Final Decision Engine — combine evidence and produce accepted, rejected, or review-required decision.

## Required stage output
Input/output references, visualization or overlay, confidence and quality metrics, warnings, errors, model/version, processing duration, and dependency status.

## Evaluation
Detection: precision, recall, mAP. Tracking: IDF1/HOTA. Corners: localization error. Quality: calibrated quality measures. OCR: per-character probability, CER/WER, exact match. Validation: rule outcome and uncertainty. Temporal: frame agreement. End-to-end: full-plate exact match, false auto-accept rate, review rate, and latency.

Model choices and target metrics are not achieved results. Use licensed representative data and leakage-controlled splits by vehicle/video/camera/location.


## Implementation status (2026-12-14)
The repository now contains a typed 14-stage catalogue and dependency-aware orchestration contract in src/bdalpr/pipeline/. It can register independent stage handlers, validate confidence/quality, record timing and isolate handler errors. Unregistered modules explicitly report not_implemented, and downstream modules do not run when dependencies are incomplete. This is only the execution framework: model architectures, trained weights, datasets, annotation/training/evaluation pipelines, calibrated thresholds and end-to-end accuracy remain unimplemented and must be delivered and measured separately.


## Bangladesh Plate Validation module baseline
A first rule-based validator is available in src/bdalpr/alpr/validation/bangladesh_plate.py and is wired as a pipeline handler after OCR Fusion. It parses the current two-line layout, normalizes Bengali digits, checks the two-digit series and four-digit serial ranges, and routes western digits, unknown/unconfigured area/class values and unsupported layouts to review. It is not a trained model, does not perform a BRTA lookup, and cannot establish vehicle ownership or legal registration. All 72 Schedule 6 registration-area labels and 31 Schedule 7 Bengali class symbols from the official 2022 Gazette are now loaded through a versioned catalogue. Historical/special plate profiles and model-based validation remain pending. See docs/BANGLADESH_PLATE_RULES.md.


## Vehicle Detection implementation boundary (2026-12-14)

The first module-specific foundation is in `src/bdalpr/alpr/detection/vehicle_detection.py`. It defines a predictor adapter contract, checks model-manifest/runtime/architecture compatibility, verifies that weights are a regular file contained under the configured model root and match the manifest SHA-256, and bounds input bytes and output detections. Output labels must be declared in the model output schema; confidence and normalized xywh boxes are validated before producing stage evidence. The output includes model version, weights hash, selected device/fallback reason and schema-v1 image overlay evidence.

This is not yet a production detector. The repository contains no production predictor implementation, trained weights or licensed training dataset. Tests use a stub predictor only. Do not register the handler or claim detection accuracy until a real licensed model/runtime, training/evaluation process and representative Bangladesh data are supplied and measured.


## Vehicle Detection ONNX runtime contract

The optional `OnnxRuntimeYoloXPredictor` supports a narrowly declared YOLOX-style ONNX output contract, not arbitrary YOLO model exports. The model manifest declares a single float32 NCHW RGB input tensor with fixed width/height, `normalization=zero_to_one`, `resize=letterbox`, `letterbox_value=114`, unique ordered class labels, `tensor_format=yolox_decoded` and `tensor_coordinate_space=letterboxed_pixels`. The decoded output tensor has shape `[N, 5 + C]` or `[1, N, 5 + C]`; each row is center-x, center-y, width, height, objectness probability and C class probabilities. The adapter multiplies objectness by the highest class probability, applies deterministic class-wise NMS and maps the box to normalized original-image coordinates.

The adapter bounds decoded image size, candidate count and output count, uses one intra-op/inter-op thread by default, and falls back to CPU if CUDA provider initialization or inference fails. The selected provider and fallback reason are retained in the stage metrics. Tests use a fake runtime and synthetic tensors. A real checkpoint must be exported to this exact tensor contract and validated before use; no generic checkpoint compatibility or accuracy is claimed.


The adapter also validates ONNX graph metadata at load time: float32 rank-4 NCHW input with matching channel/spatial dimensions, float/float16 rank-2 or rank-3 output and a class dimension consistent with the ordered label map. Dynamic symbolic dimensions are accepted. NMS is class-wise and the final global detection cap is applied after sorting all retained classes by confidence, avoiding class-order starvation.
