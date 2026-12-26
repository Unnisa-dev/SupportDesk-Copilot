"""Smoke benchmark on a fresh library. Run from the project root."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from .app.library import connect, initialize
from .app.retrieval import select_search

# Each target names the document and the section that should support the answer.
CASES = [
    ("Annual renewal refund window?", "Annual subscription policy", "Renewal refunds"),
    ("How can I stop automatic yearly billing?", "Annual subscription policy", "Cancellation"),
    ("My monthly charge appeared twice.", "Monthly subscription policy", "Renewal refunds"),
    ("Where can an administrator download invoices?", "Invoice guide", "Finding invoices"),
    ("I forgot my password.", "Account access guide", "Password recovery"),
    ("I cannot log in because I lost my credentials.", "Account access guide", "Password recovery"),
    ("I need receipts for bookkeeping.", "Invoice guide", "Finding invoices"),
    ("How long is the reset link valid?", "Account access guide", "Password recovery"),
    ("Can you calibrate a telescope?", None, None),
    ("Do you sell hiking boots?", None, None),
]


def evaluate(mode, db):
    search = select_search(mode)
    top_one = top_three = rejected = 0
    for query, title, section in CASES:
        results = search(db, query)
        targets = [(row["title"], row["section"]) for row in results]
        expected = (title, section)
        if title:
            top_one += expected in targets[:1]
            top_three += expected in targets[:3]
        else:
            rejected += not results
        print(f"  {query} -> {targets[0] if targets else 'no matches'}")
    supported = sum(title is not None for _, title, _ in CASES)
    print(f"{mode}: correct first {top_one}/{supported}, correct in top 3 {top_three}/{supported}, "
          f"out-of-scope queries with empty results {rejected}/{len(CASES) - supported}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["keyword", "hybrid", "both"], default="keyword")
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        path = Path(directory) / "benchmark.db"
        initialize(path)
        with connect(path) as connection:
            for mode in (["keyword", "hybrid"] if args.mode == "both" else [args.mode]):
                evaluate(mode, connection)
