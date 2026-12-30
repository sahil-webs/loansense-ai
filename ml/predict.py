"""Score the demo people and explain each score."""
import json
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
import xgboost

FOLDER = Path(__file__).parent
REASONS_SHOWN = 4


@lru_cache
def load() -> tuple[xgboost.Booster, dict]:
    model = xgboost.Booster(model_file=FOLDER / "model.json")
    return model, json.loads((FOLDER / "demo.json").read_text())


def explain(features: dict[str, float]) -> dict:
    """Return the estimated risk and the features that moved it most.

    XGBoost gives SHAP values: how far each feature pushed this person's score up or down from
    the average. They explain the model, not the person: they are not causes.
    """
    model, demo = load()
    row = xgboost.DMatrix(
        np.array([[features[name] for name in model.feature_names]]), feature_names=model.feature_names)
    *pushes, average = model.predict(row, pred_contribs=True)[0].tolist()
    risk = 1 / (1 + math.exp(-(sum(pushes) + average)))
    strongest = sorted(zip(model.feature_names, pushes), key=lambda pair: -abs(pair[1]))
    return {
        "risk": risk,
        "threshold": demo["threshold"],
        "flagged": risk >= demo["threshold"],
        "reasons": [{"feature": name, "value": features[name], "raises_risk": push > 0}
                    for name, push in strongest[:REASONS_SHOWN]],
    }


def demo_people() -> list[dict]:
    return [{"number": number, "defaulted": person["defaulted"]} | explain(person["features"])
            for number, person in enumerate(load()[1]["people"], 1)]
