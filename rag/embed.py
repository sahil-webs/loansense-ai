"""Turn text into 384 numbers that stand for its meaning, on this computer.

The model is all-MiniLM-L6-v2 (Apache 2.0). It is about 80 MB, so it is downloaded once, when first used.
"""
import hashlib
import io
import os
import tarfile
import uuid
from functools import lru_cache
from pathlib import Path

import numpy as np
import onnxruntime
import requests
from tokenizers import Tokenizer

URL = "https://chroma-onnx-models.s3.amazonaws.com/all-MiniLM-L6-v2/onnx.tar.gz"
SHA256 = "913d7300ceae3b2dbc2c50d1de4baacab4be7b9380491c27fab7418616a16ec3"
FOLDER = Path(__file__).parents[1] / "storage" / "models" / "all-MiniLM-L6-v2"
FILES = ("tokenizer.json", "model.onnx")
MAX_TOKENS = 256


class ModelUnavailable(Exception):
    """The model could not be downloaded."""


def download() -> None:
    try:
        response = requests.get(URL, timeout=60)
        response.raise_for_status()
    except requests.RequestException as error:
        raise ModelUnavailable("Could not download the search model. Check the internet.") from error
    # Refuse a file that is damaged or not the one we tested.
    if hashlib.sha256(response.content).hexdigest() != SHA256:
        raise ModelUnavailable("The downloaded search model is not the expected file.")
    FOLDER.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(response.content)) as archive:
        for name in FILES:
            # Rename when complete, so a stopped download never leaves half a file.
            part = FOLDER / f"{name}.{uuid.uuid4()}"
            part.write_bytes(archive.extractfile(f"onnx/{name}").read())
            os.replace(part, FOLDER / name)


@lru_cache
def load() -> tuple[Tokenizer, onnxruntime.InferenceSession]:
    if not all((FOLDER / name).exists() for name in FILES):
        download()
    tokenizer = Tokenizer.from_file(str(FOLDER / "tokenizer.json"))
    tokenizer.enable_truncation(MAX_TOKENS)
    tokenizer.enable_padding()
    return tokenizer, onnxruntime.InferenceSession(FOLDER / "model.onnx")


def embed(texts: list[str]) -> np.ndarray:
    """One row per text. Rows have length 1, so a dot product gives the cosine similarity."""
    tokenizer, model = load()
    encoded = tokenizer.encode_batch(texts)
    ids = np.array([e.ids for e in encoded], dtype=np.int64)
    mask = np.array([e.attention_mask for e in encoded], dtype=np.int64)
    words = model.run(None, {"input_ids": ids, "attention_mask": mask,
                             "token_type_ids": np.zeros_like(ids)})[0]
    # The model gives numbers for each word. Average them, leaving out the padding.
    weights = mask[:, :, None]
    vectors = (words * weights).sum(axis=1) / weights.sum(axis=1)
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)
