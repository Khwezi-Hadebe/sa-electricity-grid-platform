"""Will there be load-shedding on a given day? A probability.

Model: logistic regression on four features (recent load-shedding, recent
breakdowns, recent peak demand). It is deliberately simple: the labelled history
from the public portal is about 200 days, which is too little for anything more
complex to be trusted. It is compared with a persistence baseline ("same as the
latest day we know about").

Evaluation: the labelled days come in two blocks (2022-23, when there was
load-shedding almost every day, and 2025-26, when there was almost none), so a
single "train on the past, test on the future" split leaves one class missing.
Instead each calendar month is held out in turn (blocked cross-validation). That
is an honest measure of fit, but not a strict forward-in-time backtest.
"""

from dataclasses import dataclass

import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, precision_score, recall_score
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import StandardScaler

from gridplatform.forecasting.features import LOAD_SHEDDING_FEATURES

TARGET = "had_load_shedding"
DECISION_THRESHOLD = 0.5


@dataclass(frozen=True)
class ClassifierScore:
    name: str
    days: int
    positive_days: int
    accuracy: float
    precision: float
    recall: float
    brier: float | None


def usable_rows(frame: pd.DataFrame) -> pd.DataFrame:
    """Days with a known label and at least the recent load-shedding feature."""
    return frame.dropna(subset=[TARGET, "load_shedding_hours_last_7d"])


def train(frame: pd.DataFrame) -> Pipeline:
    rows = usable_rows(frame)
    model = make_pipeline(
        SimpleImputer(strategy="median"),
        StandardScaler(),
        LogisticRegression(class_weight="balanced", max_iter=1000),
    )
    model.fit(rows[LOAD_SHEDDING_FEATURES], rows[TARGET].astype(int))
    return model


def predict_probability(model: Pipeline, frame: pd.DataFrame) -> pd.Series:
    return pd.Series(model.predict_proba(frame[LOAD_SHEDDING_FEATURES])[:, 1], index=frame.index)


def score(name: str, actual: pd.Series, probability: pd.Series) -> ClassifierScore:
    predicted = (probability >= DECISION_THRESHOLD).astype(int)
    actual = actual.astype(int)
    return ClassifierScore(
        name=name,
        days=len(actual),
        positive_days=int(actual.sum()),
        accuracy=float((predicted == actual).mean()),
        precision=float(precision_score(actual, predicted, zero_division=0)),
        recall=float(recall_score(actual, predicted, zero_division=0)),
        brier=float(brier_score_loss(actual, probability)),
    )


def persistence_baseline(rows: pd.DataFrame) -> pd.Series:
    """Predict whatever happened on the latest known day (any shedding in the last week
    if that day is missing)."""
    return rows["had_load_shedding_lag_3d"].fillna(
        (rows["load_shedding_hours_last_7d"] > 0).astype(float)
    )


def cross_validate(frame: pd.DataFrame, max_folds: int = 10) -> list[ClassifierScore]:
    """Blocked cross-validation by calendar month: out-of-fold scores for every day."""
    rows = usable_rows(frame)
    months = pd.to_datetime(rows["date_day"]).dt.to_period("M").astype(str)
    folds = GroupKFold(n_splits=min(max_folds, months.nunique()))

    out_of_fold = pd.Series(index=rows.index, dtype=float)
    for train_idx, test_idx in folds.split(rows, groups=months):
        train_rows = rows.iloc[train_idx]
        if train_rows[TARGET].nunique() < 2:
            continue  # can't fit on one class; these days stay unscored
        model = train(train_rows)
        test_rows = rows.iloc[test_idx]
        out_of_fold[test_rows.index] = predict_probability(model, test_rows)

    scored = out_of_fold.notna()
    actual = rows.loc[scored, TARGET]
    return [
        score("Logistic regression (this project)", actual, out_of_fold[scored]),
        score("Persistence (latest known day)", actual, persistence_baseline(rows[scored])),
    ]
