"""Train and check the demo risk model. Needs requirements-train.txt.

  python -m ml.train          compare models on the validation people
  python -m ml.train --test   train the chosen model, score the test people, save everything

The test people are for the final score only. Every choice is made on the validation people.
"""
import argparse
import json
import os
from pathlib import Path

os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"  # must be set before the import

import mlflow  # noqa: E402
import numpy as np
import pandas as pd
import xgboost
from sklearn.calibration import calibration_curve
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import QuantileTransformer

from ml.data import PERSONAL, TARGET, load
from ml.features import make_features

MODEL_FILE = Path(__file__).parent / "model.json"
DEMO_FILE = Path(__file__).parent / "demo.json"
# Assumption, not a fact: missing one defaulter costs as much as wrongly flagging five good payers.
MISS_COST = 5


def split(data: pd.DataFrame):
    """60% to learn from, 20% to make choices, 20% for the final score."""
    learn, rest = train_test_split(data, test_size=0.4, stratify=data[TARGET], random_state=0)
    choose, test = train_test_split(rest, test_size=0.5, stratify=rest[TARGET], random_state=0)
    return learn, choose, test


def fit_logistic(x, y, *_):
    return make_pipeline(QuantileTransformer(output_distribution="normal", random_state=0),
                         LogisticRegression(max_iter=1000)).fit(x, y)


def fit_xgboost(x, y, x_choose, y_choose):
    # Small trees, slow learning, and stop when the validation score no longer improves.
    # No class weights: they would make the probabilities wrong. The threshold handles imbalance.
    return xgboost.XGBClassifier(
        n_estimators=2000, learning_rate=0.03, max_depth=4, min_child_weight=20, subsample=0.8,
        colsample_bytree=0.8, eval_metric="logloss", early_stopping_rounds=50, random_state=0,
    ).fit(x, y, eval_set=[(x_choose, y_choose)], verbose=False)


def score(y, p) -> dict[str, float]:
    return {
        "roc_auc": roc_auc_score(y, p),  # chance that a defaulter ranks above a good payer
        "pr_auc": average_precision_score(y, p),  # guessing at random gives the default rate
        "brier": brier_score_loss(y, p),  # average squared error of the probability
    }


def cost(y, flagged) -> float:
    """Average cost per person. Flagging nobody costs MISS_COST times the default rate."""
    return float(np.mean(np.where(y == 1, MISS_COST * ~flagged, flagged)))


def choose_threshold(y, p) -> float:
    choices = np.round(np.arange(0.05, 0.61, 0.01), 2)
    return float(min(choices, key=lambda t: cost(y, p >= t)))


def group_table(people: pd.DataFrame, p, flagged) -> pd.DataFrame:
    """How the model treats each group. None of these columns were given to the model."""
    y = people[TARGET].to_numpy()
    groups = {
        "Women": people.sex == 2, "Men": people.sex == 1,
        "Age 21-29": people.age < 30, "Age 30-39": people.age.between(30, 39),
        "Age 40-49": people.age.between(40, 49), "Age 50+": people.age >= 50,
    }
    rows = []
    for name, chosen in groups.items():
        g = chosen.to_numpy()
        rows.append({
            "group": name, "people": int(g.sum()),
            "defaulted": y[g].mean(), "predicted": p[g].mean(), "flagged": flagged[g].mean(),
            "good payers flagged": flagged[g & (y == 0)].mean(),
            "defaulters caught": flagged[g & (y == 1)].mean(),
            "roc_auc": roc_auc_score(y[g], p[g]),
        })
    return pd.DataFrame(rows).set_index("group")


def compare(learn, choose) -> None:
    y, y_choose = learn[TARGET], choose[TARGET]
    x, x_choose = make_features(learn), make_features(choose)
    personal = (learn[PERSONAL].astype(float), choose[PERSONAL].astype(float))
    trials = {
        "logistic": (fit_logistic, x, x_choose),
        "xgboost": (fit_xgboost, x, x_choose),
        "xgboost_with_personal": (fit_xgboost, x.join(personal[0]), x_choose.join(personal[1])),
    }
    results = {}
    late = (x_choose["late_now"] >= 2).to_numpy()
    results["rule: 2+ months late"] = {"cost": cost(y_choose.to_numpy(), late)}
    results["flag nobody"] = {"cost": cost(y_choose.to_numpy(), np.zeros(len(late), bool))}
    results["flag everybody"] = {"cost": cost(y_choose.to_numpy(), np.ones(len(late), bool))}
    for name, (fit, x_fit, x_check) in trials.items():
        with mlflow.start_run(run_name=name):
            p = fit(x_fit, y, x_check, y_choose).predict_proba(x_check)[:, 1]
            threshold = choose_threshold(y_choose.to_numpy(), p)
            results[name] = score(y_choose, p) | {
                "threshold": threshold, "cost": cost(y_choose.to_numpy(), p >= threshold)}
            mlflow.log_params({"model": name, "features": x_fit.shape[1], "miss_cost": MISS_COST})
            mlflow.log_metrics(results[name])
    print(pd.DataFrame(results).T.round(4).to_string())


def final(learn, choose, test) -> None:
    x_choose, y_choose = make_features(choose), choose[TARGET].to_numpy()
    model = fit_xgboost(make_features(learn), learn[TARGET], x_choose, y_choose)
    threshold = choose_threshold(y_choose, model.predict_proba(x_choose)[:, 1])

    x, y = make_features(test), test[TARGET].to_numpy()
    p = model.predict_proba(x)[:, 1]
    flagged = p >= threshold
    metrics = score(y, p) | {"threshold": threshold, "cost": cost(y, flagged),
                             "cost_flag_nobody": cost(y, np.zeros(len(y), bool)),
                             "cost_late_rule": cost(y, (x["late_now"] >= 2).to_numpy()),
                             "defaulters_caught": flagged[y == 1].mean(),
                             "good_payers_flagged": flagged[y == 0].mean(),
                             "flagged_who_default": y[flagged].mean()}
    rng = np.random.default_rng(0)
    samples = [rng.integers(0, len(y), len(y)) for _ in range(500)]
    low, high = np.percentile([roc_auc_score(y[s], p[s]) for s in samples], [2.5, 97.5])
    print(pd.Series(metrics).round(4).to_string())
    print(f"roc_auc 95% range: {low:.3f} to {high:.3f}")
    actual, predicted = calibration_curve(y, p, n_bins=10, strategy="quantile")
    print("\nCalibration, ten equal groups\n",
          pd.DataFrame({"predicted": predicted, "actual": actual}).round(3).to_string())
    print("\nGroups\n", group_table(test, p, flagged).round(3).to_string())
    importance = np.abs(model.get_booster().predict(
        xgboost.DMatrix(x), pred_contribs=True)[:, :-1]).mean(axis=0)
    print("\nAverage effect of each feature\n",
          pd.Series(importance, x.columns).sort_values(ascending=False).round(3).to_string())

    with mlflow.start_run(run_name="final"):
        mlflow.log_metrics({name: float(value) for name, value in metrics.items()})
        model.get_booster().save_model(MODEL_FILE)
        mlflow.log_artifact(MODEL_FILE)
    # Test people for the demo page: the model never learned from them.
    chosen = test.sample(12, random_state=1)
    DEMO_FILE.write_text(json.dumps({
        "threshold": threshold,
        "people": [{"features": features, "defaulted": bool(defaulted)}
                   for features, defaulted in zip(make_features(chosen).to_dict("records"),
                                                  chosen[TARGET])],
    }, indent=1) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()
    mlflow.set_tracking_uri("sqlite:///storage/mlflow.db")
    mlflow.set_experiment("risk-demo")
    learn, choose, test = split(load().set_index("id").drop_duplicates())
    if args.test:
        final(learn, choose, test)
    else:
        compare(learn, choose)


if __name__ == "__main__":
    main()
