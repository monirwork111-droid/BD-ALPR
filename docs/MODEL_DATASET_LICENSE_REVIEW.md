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

1. Keep the inference runtime adapter independent of YOLOX and ONNX Runtime packages.
2. Use ONNX Runtime as a candidate CPU deployment backend after dependency/license review; add CUDA execution only after verifying the matching runtime, CUDA and driver matrix on supported Windows hosts.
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
