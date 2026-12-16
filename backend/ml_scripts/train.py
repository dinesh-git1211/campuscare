"""Train, cross-validate, evaluate, and export the CampusCare category classifier."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    precision_recall_fscore_support,
)
from sklearn.model_selection import StratifiedKFold, cross_validate, train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline

CATEGORIES = [
    "Electrical",
    "IT / Networking",
    "Plumbing",
    "Housekeeping",
    "Infrastructure",
    "Equipment",
]

BACKEND_DIR = Path(__file__).resolve().parents[1]
DEFAULT_CSV = BACKEND_DIR / "dataset" / "complaints.csv"
DEFAULT_ARTIFACTS = BACKEND_DIR / "ml_artifacts"


def build_pipeline(model_name: str) -> Pipeline:
    clf = (
        LogisticRegression(max_iter=1000, random_state=42)
        if model_name == "LogisticRegression"
        else MultinomialNB()
    )
    return Pipeline(
        [
            (
                "tfidf",
                TfidfVectorizer(
                    ngram_range=(1, 2),
                    sublinear_tf=True,
                    stop_words="english",
                ),
            ),
            ("clf", clf),
        ]
    )


def top_features_per_class(pipeline: Pipeline, top_n: int = 10) -> dict[str, list[str]]:
    vec: TfidfVectorizer = pipeline.named_steps["tfidf"]
    clf = pipeline.named_steps["clf"]
    feature_names = np.asarray(vec.get_feature_names_out())
    # LogisticRegression exposes coef_; MultinomialNB exposes feature_log_prob_.
    weights = clf.coef_ if hasattr(clf, "coef_") else clf.feature_log_prob_
    result: dict[str, list[str]] = {}
    for idx, label in enumerate(clf.classes_):
        top_idx = np.argsort(weights[idx])[-top_n:][::-1]
        result[str(label)] = [str(feature_names[i]) for i in top_idx]
    return result


def train_and_evaluate(csv_path: Path, artifacts_dir: Path, top_n: int = 10) -> dict:
    if not csv_path.exists():
        raise FileNotFoundError(f"Dataset not found: {csv_path}")

    df = pd.read_csv(csv_path, dtype=str, keep_default_na=False)
    if list(df.columns) != ["text", "category"]:
        raise ValueError(f"Expected ['text', 'category'], got {list(df.columns)}")

    df["text"] = df["text"].str.strip().str.replace(r"\s+", " ", regex=True)
    df["category"] = df["category"].str.strip()

    invalid = set(df["category"]) - set(CATEGORIES)
    if invalid:
        raise ValueError(f"Invalid categories in CSV: {sorted(invalid)}")

    X_train, X_test, y_train, y_test = train_test_split(
        df["text"],
        df["category"],
        test_size=0.20,
        stratify=df["category"],
        random_state=42,
    )

    # Select winner strictly on 80% training split via 5-fold stratified CV.
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    cv_summary: dict[str, dict[str, float]] = {}
    for name in ("LogisticRegression", "MultinomialNB"):
        scores = cross_validate(
            build_pipeline(name),
            X_train,
            y_train,
            cv=cv,
            scoring=["accuracy", "f1_macro"],
        )
        cv_summary[name] = {
            "cv_accuracy_mean": round(float(scores["test_accuracy"].mean()), 4),
            "cv_accuracy_std": round(float(scores["test_accuracy"].std()), 4),
            "cv_f1_macro_mean": round(float(scores["test_f1_macro"].mean()), 4),
            "cv_f1_macro_std": round(float(scores["test_f1_macro"].std()), 4),
        }

    winner_name = max(cv_summary, key=lambda k: cv_summary[k]["cv_f1_macro_mean"])
    winner = build_pipeline(winner_name)
    winner.fit(X_train, y_train)

    # Single honest evaluation on the unseen 20% test split.
    y_pred = winner.predict(X_test)
    acc = float(accuracy_score(y_test, y_pred))
    macro_p, macro_r, macro_f1, _ = precision_recall_fscore_support(
        y_test, y_pred, labels=CATEGORIES, average="macro", zero_division=0
    )
    report = classification_report(
        y_test, y_pred, labels=CATEGORIES, output_dict=True, zero_division=0
    )
    cm = confusion_matrix(y_test, y_pred, labels=CATEGORIES)
    top_ngrams = top_features_per_class(winner, top_n=top_n)

    per_class = {
        cat: {
            "precision": round(float(report[cat]["precision"]), 4),
            "recall": round(float(report[cat]["recall"]), 4),
            "f1_score": round(float(report[cat]["f1-score"]), 4),
            "support": int(report[cat]["support"]),
        }
        for cat in CATEGORIES
    }

    metrics = {
        "dataset_rows": int(len(df)),
        "train_rows": int(len(X_train)),
        "test_rows": int(len(X_test)),
        "random_state": 42,
        "cv_folds": 5,
        "cv_results": cv_summary,
        "selected_model": winner_name,
        "test_metrics": {
            "accuracy": round(acc, 4),
            "macro_precision": round(float(macro_p), 4),
            "macro_recall": round(float(macro_r), 4),
            "macro_f1": round(float(macro_f1), 4),
        },
        "per_class_metrics": per_class,
        "confusion_matrix": {
            "labels": CATEGORIES,
            "matrix": cm.tolist(),
        },
        "top_tfidf_ngrams": top_ngrams,
    }

    artifacts_dir.mkdir(parents=True, exist_ok=True)
    model_path = artifacts_dir / "category_classifier.joblib"
    metrics_path = artifacts_dir / "metrics.json"
    joblib.dump(winner, model_path)
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    print("=== 5-Fold Stratified CV (80% Train Split Only) ===")
    for name, res in cv_summary.items():
        print(
            f"  {name:<20} F1-macro={res['cv_f1_macro_mean']:.4f} (+/- {res['cv_f1_macro_std']:.4f})  "
            f"Acc={res['cv_accuracy_mean']:.4f}"
        )
    print(f"Selected winner: {winner_name}\n")

    print("=== Unseen 20% Test Set Evaluation ===")
    print(
        f"  Accuracy: {acc:.4f} | Macro P: {macro_p:.4f} | "
        f"Macro R: {macro_r:.4f} | Macro F1: {macro_f1:.4f}\n"
    )
    print(classification_report(y_test, y_pred, labels=CATEGORIES, digits=4, zero_division=0))

    print("=== 6x6 Confusion Matrix (rows=true, cols=pred) ===")
    cm_df = pd.DataFrame(cm, index=CATEGORIES, columns=CATEGORIES)
    print(cm_df.to_string())

    print(f"\nSaved model   -> {model_path}")
    print(f"Saved metrics -> {metrics_path}")
    return metrics


def self_check() -> None:
    import tempfile

    samples = {
        "Electrical": "Ceiling fan sparking wire socket switchboard power mcb",
        "IT / Networking": "Campus wifi internet router ethernet lan portal dns",
        "Plumbing": "Leaking washbasin tap pipe burst drain toilet flush water",
        "Housekeeping": "Overflowing dustbin dirty washroom sweep mop odor litter",
        "Infrastructure": "Broken wooden bench door lock shattered window floor tile",
        "Equipment": "Classroom projector smartboard microscope printer monitor mouse",
    }
    rows = [
        {"text": f"{phrase} room {i} — issue {i}", "category": cat}
        for cat, phrase in samples.items()
        for i in range(15)
    ]
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        csv_file = tmp_path / "complaints.csv"
        pd.DataFrame(rows).to_csv(csv_file, index=False)
        metrics = train_and_evaluate(csv_file, tmp_path / "artifacts", top_n=5)
        assert (tmp_path / "artifacts" / "category_classifier.joblib").exists()
        assert (tmp_path / "artifacts" / "metrics.json").exists()
        assert len(metrics["confusion_matrix"]["matrix"]) == 6
        assert len(metrics["top_tfidf_ngrams"]) == 6
    print("\nSelf-check passed.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Train CampusCare complaint category classifier.")
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    parser.add_argument("--artifacts", type=Path, default=DEFAULT_ARTIFACTS)
    parser.add_argument("--top-n", type=int, default=10)
    parser.add_argument("--self-test", action="store_true", help="Run synthetic smoke test.")
    args = parser.parse_args()

    if args.self_test:
        self_check()
        return
    train_and_evaluate(args.csv, args.artifacts, top_n=args.top_n)


if __name__ == "__main__":
    main()
