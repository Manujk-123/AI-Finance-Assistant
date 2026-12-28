"""Spending-category classifier: TF-IDF (words + character n-grams) -> Logistic Regression."""
import logging
import re
import threading

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import FeatureUnion, Pipeline

from app.config import settings
from app.ml.data_gen import generate

log = logging.getLogger(__name__)
_lock = threading.RLock()
_model: Pipeline | None = None


def normalise(text: str) -> str:
    """Lowercase and hide the digits: amounts, dates and reference numbers say nothing about the category."""
    return re.sub(r"\d+", "0", text.lower())


def _build() -> Pipeline:
    return Pipeline([
        ("features", FeatureUnion([
            ("words", TfidfVectorizer(ngram_range=(1, 2), min_df=1, sublinear_tf=True)),
            ("chars", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2, sublinear_tf=True)),
        ])),
        ("clf", LogisticRegression(max_iter=1000, C=8.0)),
    ])


def train(extra: list[tuple[str, str]] | None = None, extra_weight: int = 5) -> dict:
    """Train on the synthetic set plus the user's hand-corrected rows (repeated so they count for more)."""
    rows = generate()
    X, y = [normalise(t) for t, _ in rows], [c for _, c in rows]
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, random_state=1, stratify=y)

    holdout = _build().fit(X_tr, y_tr)
    acc = accuracy_score(y_te, holdout.predict(X_te))

    corrected = extra or []
    X_all = X + [normalise(t) for t, _ in corrected] * extra_weight
    y_all = y + [c for _, c in corrected] * extra_weight
    final = _build().fit(X_all, y_all)

    settings.artifacts_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(final, settings.artifacts_dir / "categorizer.joblib")
    global _model
    with _lock:
        _model = final
    return {"holdout_accuracy": round(float(acc), 4), "train_rows": len(X_all), "user_corrections_used": len(corrected)}


def get_model() -> Pipeline:
    global _model
    if _model is None:
        with _lock:
            if _model is None:
                path = settings.artifacts_dir / "categorizer.joblib"
                if path.exists():
                    _model = joblib.load(path)
                else:
                    log.info("no trained categorizer found, training one now")
                    train()
    return _model  # type: ignore[return-value]


def categorize(text: str, txn_type: str, method: str) -> tuple[str, float | None]:
    """Returns (category, confidence). Money coming in is 'Income'; the model is only for spending."""
    if txn_type == "credit":
        return "Income", None
    model = get_model()
    proba = model.predict_proba([normalise(text)])[0]
    best = int(proba.argmax())
    conf = float(proba[best])
    if conf < settings.min_confidence:
        return "Other", conf  # honest "don't know" beats a confident wrong answer
    return str(model.classes_[best]), conf
