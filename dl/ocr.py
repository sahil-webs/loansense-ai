"""Turn a picture of a page into lines of text.

The OCR models come inside the rapidocr package, so no page ever leaves this computer.
"""
import threading
from dataclasses import dataclass
from functools import lru_cache
from statistics import median

import numpy as np
from PIL import Image
from rapidocr import RapidOCR

THREADS = -1  # -1 lets the library choose; the scoring script uses 1 per process
MAX_SIDE = 2000  # bigger pictures are slower to read and not more accurate

_lock = threading.Lock()  # one page at a time, because uploads arrive on several threads


@dataclass
class Line:
    text: str
    confidence: float  # 0 to 1: how sure the OCR model is of its least certain piece


@lru_cache
def _engine() -> RapidOCR:
    return RapidOCR(params={
        "Global.log_level": "critical",
        "EngineConfig.onnxruntime.intra_op_num_threads": THREADS,
    })


def read_image(image: Image.Image) -> list[Line]:
    image = image.convert("RGB")
    image.thumbnail((MAX_SIDE, MAX_SIDE))
    pixels = np.array(image)[:, :, ::-1]  # the models expect blue-green-red order
    with _lock:
        result = _engine()(pixels)
    if result.boxes is None:
        return []
    return join_rows(result.boxes, result.txts, result.scores)


def join_rows(boxes, texts, scores) -> list[Line]:
    """Join pieces of text that sit side by side.

    OCR returns "Gross Salary" and "40,000" as separate boxes. We need them on one line.
    Each box is four corners: top left, top right, bottom right, bottom left.
    """
    boxes = np.asarray(boxes, dtype=float)
    # Measure how tilted the page is, using the top edges of the boxes, and undo it.
    edges = boxes[:, 1] - boxes[:, 0]
    angle = median(np.arctan2(edges[:, 1], edges[:, 0]))
    centres = boxes.mean(axis=1)
    x = centres[:, 0] * np.cos(angle) + centres[:, 1] * np.sin(angle)
    y = centres[:, 1] * np.cos(angle) - centres[:, 0] * np.sin(angle)
    height = median(np.linalg.norm(boxes[:, 3] - boxes[:, 0], axis=1))

    rows: list[list[int]] = []
    for i in np.argsort(y):
        if rows and y[i] - y[rows[-1][0]] < height / 2:
            rows[-1].append(i)
        else:
            rows.append([i])
    lines = []
    for row in rows:
        row.sort(key=lambda i: x[i])
        lines.append(Line(" ".join(texts[i] for i in row), float(min(scores[i] for i in row))))
    return lines
