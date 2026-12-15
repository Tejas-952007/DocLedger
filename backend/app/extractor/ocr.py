"""OpenCV camera-photo preprocessing and RapidOCR text extraction."""

import io
from typing import List, Tuple
import cv2
import numpy as np
from PIL import Image, ImageOps
from rapidocr_onnxruntime import RapidOCR

_ocr_engine: RapidOCR | None = None


def _get_ocr() -> RapidOCR:
    global _ocr_engine
    if _ocr_engine is None:
        _ocr_engine = RapidOCR()
    return _ocr_engine


def _preprocess_camera_image(img_bgr: np.ndarray) -> np.ndarray:
    """Normalize lighting, remove shadows, and enhance contrast for camera photos."""
    h, w = img_bgr.shape[:2]
    if max(h, w) < 1400:
        scale = 1400 / max(h, w)
        img_bgr = cv2.resize(img_bgr, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_CUBIC)

    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)

    # Estimate uneven illumination / paper shadows via large morphological closing
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (35, 35))
    background = cv2.morphologyEx(gray, cv2.MORPH_CLOSE, kernel)
    normalized = cv2.divide(gray, background, scale=255)

    # Gentle CLAHE contrast boost without harsh binarization
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(normalized)
    return cv2.cvtColor(enhanced, cv2.COLOR_GRAY2BGR)


def _group_ocr_lines(results: List[Tuple]) -> str:
    """Sort OCR boxes top-to-bottom and join words on the same horizontal line."""
    if not results:
        return ""

    items = []
    for box, text, score in results:
        if not text or not str(text).strip():
            continue
        ys = [pt[1] for pt in box]
        xs = [pt[0] for pt in box]
        cy = sum(ys) / len(ys)
        height = max(ys) - min(ys)
        items.append((cy, min(xs), height, str(text).strip()))

    if not items:
        return ""

    items.sort(key=lambda x: x[0])
    avg_h = max(10.0, sum(i[2] for i in items) / len(items))
    line_tol = avg_h * 0.6

    lines: List[List[Tuple[float, float, float, str]]] = []
    for item in items:
        if not lines or abs(item[0] - lines[-1][0][0]) > line_tol:
            lines.append([item])
        else:
            lines[-1].append(item)

    output_lines = []
    for line in lines:
        line.sort(key=lambda x: x[1])
        output_lines.append(" ".join(word[3] for word in line))
    return "\n".join(output_lines)


def run_ocr_on_bytes(image_bytes: bytes) -> str:
    """Run RapidOCR on raw image bytes with camera-photo preprocessing."""
    pil_img = Image.open(io.BytesIO(image_bytes))
    pil_img = ImageOps.exif_transpose(pil_img).convert("RGB")
    img_bgr = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)

    ocr = _get_ocr()
    preprocessed = _preprocess_camera_image(img_bgr)
    res_pre, _ = ocr(preprocessed)
    text_pre = _group_ocr_lines(res_pre or [])

    # Also run on original if preprocessed text looks sparse
    if len(text_pre.strip()) < 80:
        res_raw, _ = ocr(img_bgr)
        text_raw = _group_ocr_lines(res_raw or [])
        return text_pre if len(text_pre) >= len(text_raw) else text_raw

    return text_pre
