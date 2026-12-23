"""Validate and clean backend/dataset/complaints.csv before train/test splitting."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

VALID_CATEGORIES = (
    "Electrical",
    "IT / Networking",
    "Plumbing",
    "Housekeeping",
    "Infrastructure",
    "Equipment",
)

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)")
ENROLLMENT_RE = re.compile(r"\b\d{2}[A-Z]{2,5}\d{3,}\b|(?<!\d)\d{11,}(?!\d)")

DEFAULT_CSV = Path(__file__).resolve().parents[1] / "dataset" / "complaints.csv"


def clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip())


def find_pii(text: str) -> list[str]:
    hits = []
    if EMAIL_RE.search(text):
        hits.append("email")
    if PHONE_RE.search(text):
        hits.append("phone")
    if ENROLLMENT_RE.search(text):
        hits.append("enrollment_id")
    return hits


def find_near_duplicates(texts: list[str], threshold: float) -> list[tuple[int, int, float]]:
    if len(texts) < 2:
        return []
    # Cosine similarity on TF-IDF catches minor rewrites that would leak across train/test.
    matrix = TfidfVectorizer(ngram_range=(1, 2), lowercase=True).fit_transform(texts)
    sim = (matrix @ matrix.T).toarray()
    rows, cols = np.where(np.triu(sim, k=1) >= threshold)
    return [(int(i), int(j), float(sim[i, j])) for i, j in zip(rows, cols)]


def validate(csv_path: Path, threshold: float = 0.85, fix: bool = False) -> int:
    if not csv_path.exists():
        print(f"ERROR: File not found: {csv_path}")
        return 1

    df = pd.read_csv(csv_path, dtype=str, keep_default_na=False)
    if list(df.columns) != ["text", "category"]:
        print(f"ERROR: Expected columns ['text', 'category'], got {list(df.columns)}")
        return 1

    df["text"] = df["text"].map(clean_text)
    df["category"] = df["category"].map(clean_text)

    errors = 0

    # 1. Missing / blank cells
    blanks = df[(df["text"] == "") | (df["category"] == "")]
    if not blanks.empty:
        print(f"ERROR: {len(blanks)} blank row(s) at CSV lines: {(blanks.index + 2).tolist()}")
        errors += len(blanks)

    # 2. Invalid category labels (must match PostgreSQL departments.name verbatim)
    invalid = df[~df["category"].isin(VALID_CATEGORIES)]
    if not invalid.empty:
        print(f"ERROR: {len(invalid)} invalid category label(s): {invalid['category'].unique().tolist()}")
        errors += len(invalid)

    # 3. PII scan
    pii_rows = [(idx + 2, hits) for idx, t in enumerate(df["text"]) if (hits := find_pii(t))]
    if pii_rows:
        print(f"ERROR: PII pattern(s) found in {len(pii_rows)} row(s): {pii_rows[:10]}")
        errors += len(pii_rows)

    # 4. Exact duplicates (case-insensitive)
    norm = df["text"].str.lower()
    exact_mask = norm.duplicated(keep="first")
    exact_count = int(exact_mask.sum())
    if exact_count:
        print(f"WARN: {exact_count} exact duplicate(s) found.")

    # 5. Near-duplicates on remaining unique rows
    unique_df = df[~exact_mask].reset_index(drop=True)
    near_pairs = find_near_duplicates(unique_df["text"].tolist(), threshold)
    if near_pairs:
        print(f"WARN: {len(near_pairs)} near-duplicate pair(s) (cosine >= {threshold}):")
        for i, j, score in near_pairs[:10]:
            print(f"  [{score:.2f}] ({unique_df.at[i, 'category']}) {unique_df.at[i, 'text'][:70]}")
            print(f"         ({unique_df.at[j, 'category']}) {unique_df.at[j, 'text'][:70]}")

    if fix and (exact_count or near_pairs):
        drop_idx = {j for _, j, _ in near_pairs}
        cleaned = unique_df.drop(index=list(drop_idx)).reset_index(drop=True)
        cleaned.to_csv(csv_path, index=False)
        print(f"FIXED: Removed {len(df) - len(cleaned)} duplicate row(s). Saved {len(cleaned)} rows to {csv_path}.")
        df = cleaned
    elif exact_count or near_pairs:
        errors += exact_count + len(near_pairs)

    # 6. Class balance summary
    print("\nClass balance:")
    counts = df["category"].value_counts().reindex(VALID_CATEGORIES, fill_value=0)
    for cat, count in counts.items():
        print(f"  {cat:<18} {count}")
    print(f"  {'TOTAL':<18} {len(df)}")

    if errors:
        print("\nFAILED validation. Re-run with --fix to drop duplicates, or fix reported errors manually.")
        return 1
    print("\nPASSED validation. Dataset is ready for Step 3 (train.py).")
    return 0


def self_check() -> None:
    assert find_pii("Contact test@paruluniversity.ac.in or 9876543210") == ["email", "phone"]
    assert find_pii("Roll 24BCA0192 reported a broken fan in Room 204") == ["enrollment_id"]
    assert find_pii("Ceiling fan not spinning in Room 204 — Academic Block B") == []
    pairs = find_near_duplicates(
        [
            "Ceiling fan not spinning in Room 204 — middle fan stopped working",
            "Ceiling fan not spinning in Room 204 — middle fan stopped working today",
            "Campus wifi keeps disconnecting on Library floor 2",
        ],
        threshold=0.85,
    )
    assert len(pairs) == 1 and pairs[0][:2] == (0, 1)
    print("Self-check passed.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate and clean CampusCare complaints CSV.")
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    parser.add_argument("--threshold", type=float, default=0.85)
    parser.add_argument("--fix", action="store_true", help="Drop exact/near-duplicates in-place.")
    parser.add_argument("--self-test", action="store_true", help="Run built-in unit checks.")
    args = parser.parse_args()

    if args.self_test:
        self_check()
        return
    sys.exit(validate(args.csv, threshold=args.threshold, fix=args.fix))


if __name__ == "__main__":
    main()