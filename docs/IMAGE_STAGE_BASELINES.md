# Image-stage baseline implementation

Commit `dd107852c9495a4696528c24328ac3e2a1e9efb3` adds `src/bdalpr/alpr/image_stages.py`.

## Implemented utilities

- `create_image_quality_handler()`: Pillow-based image dimension, edge/blur proxy, grayscale contrast, dark/bright clipping and composite quality indicators. Low-resolution, possible blur, under/over-exposure or heuristic score under 0.70 produce `review_required`.
- `create_image_enhancement_handler(output_dir)`: writes a separate mild contrast/sharpness enhanced PNG, leaves source untouched, reports factors and provenance, and explicitly states that no character evidence is synthesized.

## Contract and limits

- Input must be supplied in `PipelineContext.metadata["image_path"]`.
- These are deterministic computer-vision/image-processing baselines, **not trained AI models**. Quality values are heuristic and uncalibrated; they must not be interpreted as a 95% confidence probability.
- Handler factories are not registered in the production default pipeline yet. Pipeline dependency order requires real upstream plate detection/rectification first.
- No test suite has been run for this commit yet. Tests are intentionally deferred to the requested final verification pass.
- Production models, weights, labeled Bangladesh datasets, OCR/detection/tracking, dashboard integration and native Windows acceptance remain separate outstanding work.
