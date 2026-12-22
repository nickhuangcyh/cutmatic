# Bundled models

| File | Source | License | SHA-256 |
|---|---|---|---|
| `face_detection_yunet_2023mar.onnx` | [opencv_zoo / face_detection_yunet](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet) | MIT (`LICENSE-yunet.txt`) | `8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4` |

Used by `scripts/redact.py` through `cv2.FaceDetectorYN` (OpenCV ≥ 4.8) to find faces to pixelate. The same file ships with video-quality.
