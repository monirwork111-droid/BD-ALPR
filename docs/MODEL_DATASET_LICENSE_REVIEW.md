# Model and Dataset License Review

**Reviewed:** 2026-12-14  
**Scope:** First Vehicle Detection module; Windows EXE/MSI distribution  
**Decision:** Do not bundle third-party pretrained checkpoints or restricted benchmark images until the exact artifact/data rights are documented.

## Candidate inference stack

- **YOLOX source implementation:** the official Megvii-BaseDetection/YOLOX repository identifies its source code as Apache-2.0. This is a candidate architecture implementation, not a blanket license grant for every checkpoint or training image.
- **ONNX Runtime:** the official Microsoft repository identifies ONNX Runtime as MIT-licensed. This is a candidate deployment runtime for CPU inference and supported execution providers.
- **Checkpoint restriction:** the official YOLOX repository's code license does not, by itself, establish that every linked pretrained checkpoint can be redistributed inside a proprietary Windows installer. A public YOLOX issue specifically asks Megvii to clarify commercial use and redistribution rights for official pretrained checkpoints; the issue is open. Until written/clear checkpoint-specific permission is available, do not bundle official YOLOX weights.

## Dataset findings

- **BDD100K:** the official BDD100K license text grants educational, research and not-for-profit use, and limits commercial use to BDD/BAIR Commons members and affiliates, with a commercial licensing contact. Do not use its data/labels for commercial training or ship derived dataset artifacts without an applicable grant.
- **COCO:** COCO annotations and website are CC BY 4.0, but the COCO Consortium states that it does not own image copyrights; image use must follow Flickr terms and users accept responsibility for image use. The annotation license is not a blanket commercial license for every image.
- **Bangladesh-specific training data:** prefer images/video collected by the project owner or supplied by a customer with written rights covering model training, evaluation, retention, and product distribution. Record consent/authorization, source, capture date, permitted purpose, retention, and any privacy restrictions in each dataset manifest.

## Implementation decision

1. Keep the model adapter independent of YOLOX training/source code; use ONNX Runtime through the optional, separately packaged Python inference extra.
2. The Windows build now includes the ONNX Runtime CPU wheel as a candidate deployment runtime. CUDA execution is optional and must be verified against the matching runtime, CUDA and driver matrix on supported Windows hosts.
3. Train/fine-tune on a project-owned or explicitly licensed Bangladesh road-vehicle dataset. Do not assume BDD100K or COCO images are cleared for commercial use.
4. Record source-code license, checkpoint license, training-data license, attribution obligations, redistribution rights, model hash and training dataset version separately in the model package.
5. Do not bundle a checkpoint in EXE/MSI until legal review confirms both inference use and redistribution rights for the exact checkpoint and training data.

## Sources

- YOLOX official repository and source license: https://github.com/Megvii-BaseDetection/YOLOX
- YOLOX checkpoint licensing clarification request (open issue): https://github.com/Megvii-BaseDetection/YOLOX/issues/1915
- ONNX Runtime official repository and MIT license: https://github.com/microsoft/onnxruntime
- BDD100K official license text: https://github.com/bdd100k/bdd100k/blob/master/doc/source/license.rst
- COCO terms of use: https://cocodataset.org/dataset/termsofuse.htm

This is an engineering due-diligence record, not legal advice. Recheck upstream terms and obtain qualified legal review before commercial distribution.


## Adapter implementation update

The project now has an ONNX Runtime CPU adapter for a manifest-declared YOLOX decoded tensor contract. This is an inference-runtime implementation only; it does not grant checkpoint rights or provide a trained model. No official YOLOX checkpoint or benchmark dataset is bundled. The adapter's tensor format and preprocessing contract are documented in [VEHICLE_DETECTION_ONNX_CONTRACT.md](VEHICLE_DETECTION_ONNX_CONTRACT.md).


## Application evidence workflow

The Model Hub records evidence separately for each signed package version. The desktop can upload PDF, UTF-8 TXT, PNG or JPEG evidence through the authenticated local API (25 MiB maximum). The server computes SHA-256, stores the file content-addressed, and verifies the stored bytes again when a license declaration references the uploaded document. The review record binds to the exact license ID declared in the signed model manifest. Activation and rollback require approved evidence for the exact target version.

This is an evidence-management control, not an automated legal opinion. Basic file-signature/UTF-8 checks do not provide malware scanning or full document validation. A qualified reviewer must inspect the evidence and establish that the rights cover the exact model checkpoint, training data, commercial use, attribution and redistribution. The current reviewer ID is a caller-supplied label behind a shared local API token, not a verified personal identity or RBAC role. Legal approval, per-user identity/RBAC, revocation/expiry and evidence retention policies remain release requirements.
