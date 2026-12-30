"""Train an image model to tell page types apart. Needs requirements-train.txt.

Transfer learning: MobileNetV3 already learned to see edges, lines and textures from more than
a million photos. We keep all of that fixed and train only one new layer for our four types.

Checking is by layout: every layout is tested by a model that never saw it in training.
A random split would put near-copies of the same layout on both sides and look far too good.

  python -m dl.train_page_type            check by layout
  python -m dl.train_page_type --random   the misleading random split, for comparison
  python -m dl.train_page_type --unseen   train on all practice layouts, score the unseen ones
"""
import argparse
import random
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import timm
import torch
from PIL import ImageOps

from data import pages

WEIGHTS = ("https://github.com/huggingface/pytorch-image-models/releases/download/"
           "v0.1-weights/mobilenetv3_large_100_ra-f55367f5.pth")
SIZE = 384
KINDS = list(pages.PRACTICE)
CONDITIONS = ["clean", "scan", "photo"]


def to_input(image) -> np.ndarray:
    """Fit the page in a white square, and scale the pixels the way MobileNet expects."""
    square = ImageOps.pad(image.convert("L"), (SIZE, SIZE), color=255)
    pixels = np.repeat(np.asarray(square, dtype=np.float32)[None] / 255, 3, axis=0)
    mean, std = np.array([[0.485, 0.456, 0.406], [0.229, 0.224, 0.225]], dtype=np.float32)
    return (pixels - mean[:, None, None]) / std[:, None, None]


def make_inputs(job):
    group, kind, name, count = job
    layout = getattr(pages, group)[kind][name]
    rng = random.Random(f"train-{name}")
    return np.stack([to_input(pages.make_page(layout, CONDITIONS[i % 3], rng))
                     for i in range(count)])


def features(group: str, count: int) -> dict[tuple[str, str], torch.Tensor]:
    """What the fixed part of the model sees in each page: 1,280 numbers per page."""
    jobs = [(group, kind, name, count) for kind in KINDS for name in getattr(pages, group)[kind]]
    with ProcessPoolExecutor(4) as pool:
        inputs = list(pool.map(make_inputs, jobs))
    model = timm.create_model("mobilenetv3_large_100")
    model.load_state_dict(torch.hub.load_state_dict_from_url(WEIGHTS, check_hash=True))
    model.reset_classifier(0)
    model.eval()
    with torch.inference_mode():
        return {(kind, name): model(torch.from_numpy(x)).clone()
                for (_, kind, name, _), x in zip(jobs, inputs)}


def train_layer(data: dict[tuple[str, str], torch.Tensor]):
    """The training loop: guess, measure the error, adjust the weights, repeat."""
    torch.manual_seed(0)
    x = torch.cat(list(data.values()))
    y = torch.cat([torch.full((len(v),), KINDS.index(kind)) for (kind, _), v in data.items()])
    mean, std = x.mean(0), x.std(0) + 1e-6
    layer = torch.nn.Linear(x.shape[1], len(KINDS))
    # Kinds with fewer layouts have fewer pages, so each of their pages counts for more.
    weight = len(y) / (len(KINDS) * torch.bincount(y).float())
    loss_function = torch.nn.CrossEntropyLoss(weight=weight)
    optimizer = torch.optim.AdamW(layer.parameters(), lr=1e-3, weight_decay=0.1)
    for _ in range(200):
        loss = loss_function(layer((x - mean) / std), y)
        optimizer.zero_grad()
        loss.backward()
        optimizer.step()
    return lambda new: layer((new - mean) / std).softmax(1).detach()


def report(scores: dict[tuple[str, str], torch.Tensor]) -> None:
    total = Counter()
    by_kind = defaultdict(Counter)
    for (kind, name), probabilities in scores.items():
        guesses = Counter(KINDS[i] for i in probabilities.argmax(1).tolist())
        by_kind[kind].update(correct=guesses[kind], pages=len(probabilities))
        total.update(correct=guesses[kind], pages=len(probabilities))
        print(f"{kind:15} {name:18} {guesses[kind]:3}/{len(probabilities):<3} {dict(guesses)}")
    for kind, count in by_kind.items():
        print(f"{kind}: {count['correct']} of {count['pages']}")
    print(f"All: {total['correct']} of {total['pages']}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--unseen", action="store_true")
    parser.add_argument("--random", action="store_true")
    parser.add_argument("--pages", type=int, default=24, help="pages per layout")
    args = parser.parse_args()
    start = time.time()
    practice = features("PRACTICE", args.pages)
    if args.unseen:
        predict = train_layer(practice)
        report({key: predict(x) for key, x in features("UNSEEN", args.pages).items()})
    elif args.random:  # the same layouts on both sides
        predict = train_layer({key: x[::2] for key, x in practice.items()})
        report({key: predict(x[1::2]) for key, x in practice.items()})
    else:
        report({key: train_layer({k: v for k, v in practice.items() if k != key})(x)
                for key, x in practice.items()})
    print(f"{time.time() - start:.0f} seconds")


if __name__ == "__main__":
    main()
