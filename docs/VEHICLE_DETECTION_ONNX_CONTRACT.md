# Vehicle Detection ONNX Runtime Contract

**Status:** adapter implemented; production model package and CI verification pending.

## Supported model package

- `format=onnx`
- `runtime=onnxruntime`
- `architecture=yolox`
- Manifest `weights_path` and `weights_sha256` must pass the existing artifact-root and hash verification before the adapter is loaded.
- The exact checkpoint must have documented inference and redistribution rights. See [MODEL_DATASET_LICENSE_REVIEW.md](MODEL_DATASET_LICENSE_REVIEW.md).

## Manifest input schema

The `input_schema` must declare one input tensor:

- `width`, `height`: integer from 32 through 4096.
- `layout=NCHW`, `dtype=float32`, `color=RGB`.
- Optional `tensor_name`; if omitted, the ONNX graph must expose exactly one input.

The `preprocessing` object must declare:

- `normalization=zero_to_one`.
- `resize=letterbox`.
- `letterbox_value=114`.

The adapter applies EXIF orientation, checks the decoded image pixel limit before loading pixels, converts to RGB, letterboxes to the declared dimensions, scales values to [0, 1], and creates a float32 NCHW batch tensor. Install the `inference` extra, which includes NumPy, CPU ONNX Runtime and Pillow.

## Manifest output schema

The `output_schema` must declare:

- `task=object_detection`.
- `coordinate_space=normalized` for the adapter's final output.
- `tensor_format=yolox_decoded`.
- `tensor_coordinate_space=letterboxed_pixels`.
- `labels`: unique ordered non-empty class names.
- Optional `tensor_name`; if omitted, the ONNX graph must expose exactly one output.

The raw tensor shape must be `[N, 5 + C]` or `[1, N, 5 + C]`, where C equals the number of labels. Each row is:

`[center_x, center_y, width, height, objectness, class_0, ..., class_C]`

Coordinates are pixels in the letterboxed model input. Objectness and class values must be finite probabilities in [0, 1]. Final confidence is objectness × highest class probability. The adapter applies class-wise NMS and restores coordinates to the original image before returning normalized xywh boxes.

## Runtime and limits

- CPUExecutionProvider is the default.
- CUDAExecutionProvider is used only if requested/automatic and reported available. Session initialization or inference errors trigger a CPU retry; the actual selected provider and fallback reason are recorded.
- Default ONNX intra-op and inter-op thread counts are each 1.
- Default decoded-image limit: 50 megapixels.
- Default candidate limit: 10,000.
- Default final detection limit: 500.
- Default score threshold: 0.25; class-wise NMS IoU threshold: 0.45.

## Important limitations

This adapter is not a trained model and does not ship weights. It only supports the declared YOLOX decoded output contract; raw YOLOX head outputs and other YOLO variants need a separately implemented and tested decoder. Tests use a fake ONNX Runtime and synthetic tensor data. No real detection accuracy or Bangladesh-road performance is claimed. The default pipeline handler remains unregistered until a licensed checkpoint and representative dataset pass evaluation.
