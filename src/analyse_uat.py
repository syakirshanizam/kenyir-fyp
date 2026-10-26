"""UAT analysis: mean questionnaire score per category and task completion rate.

Fill in a copy of docs/uat_results_template.csv (one row per tester), then run from the project root:
    python src/analyse_uat.py docs/uat_results.csv
"""
import argparse
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FILE = ROOT / "docs" / "uat_results.csv"

N_TASKS = 10
# Item codes must match docs/uat_questionnaire.md
CATEGORIES = {
    "Ease of use": ["ease1", "ease2", "ease3"],
    "Clarity of information": ["clarity1", "clarity2", "clarity3"],
    "Navigation": ["nav1", "nav2", "nav3"],
    "Usefulness of predictions": ["useful1", "useful2", "useful3"],
}
# Acceptance targets from docs/uat_plan.md section 7
TARGET_SCORE = 3.5
TARGET_COMPLETION = 0.80
TARGET_TASK_COMPLETION = 0.60


def load_results(path):
    """Read the filled CSV and check every answer is valid. Returns (results, done) where done is True/False per task."""
    if not Path(path).exists():
        raise SystemExit(f"{path} not found. Copy docs/uat_results_template.csv to docs/uat_results.csv and fill it in.")
    df = pd.read_csv(path, dtype={"tester_id": str})
    if df.empty:
        raise SystemExit(f"{path} has no tester rows yet. Fill in one row per tester first.")

    tasks = [f"T{k}" for k in range(1, N_TASKS + 1)]
    likert = [c for items in CATEGORIES.values() for c in items]
    needed = [f"{t}_done" for t in tasks] + [f"{t}_time_s" for t in tasks] + likert
    missing = [c for c in needed if c not in df.columns]
    if missing:
        raise SystemExit(f"Missing columns: {missing}. Start from docs/uat_results_template.csv.")

    # Accept "Yes", " yes " etc., but stop on anything else so a typo cannot count as a failed task
    answers = df[[f"{t}_done" for t in tasks]].apply(lambda s: s.astype(str).str.strip().str.lower())
    bad = ~answers.isin(["yes", "no"])
    if bad.any(axis=None):
        rows = df.loc[bad.any(axis=1), "tester_id"].tolist()
        raise SystemExit(f"Task completion must be 'yes' or 'no'. Check testers: {rows}")
    done = (answers == "yes").set_axis(tasks, axis=1)

    # Blank Likert answers (question skipped) become NaN and are left out of the means
    df[likert] = df[likert].apply(pd.to_numeric, errors="coerce")
    out_of_range = df[likert].notna() & ~df[likert].isin([1, 2, 3, 4, 5])
    if out_of_range.any(axis=None):
        rows = df.loc[out_of_range.any(axis=1), "tester_id"].tolist()
        raise SystemExit(f"Questionnaire answers must be whole numbers 1 to 5. Check testers: {rows}")
    return df, done


def category_scores(df):
    """Mean of all answers in each category (pooled over testers and items) and the number of answers used."""
    rows = []
    for name, items in CATEGORIES.items():
        # One long list of all answers in the category; dropna() removes skipped questions so they are not counted
        values = df[items].stack().dropna()
        rows.append({"Category": name, "Mean": values.mean(), "SD": values.std(), "Answers": len(values)})
    return pd.DataFrame(rows).set_index("Category")


def task_summary(df, done):
    """Completion rate per task, and the median time of the testers who completed it."""
    rows = []
    for task in done.columns:
        times = pd.to_numeric(df[f"{task}_time_s"], errors="coerce")
        # Median over successful attempts only: a tester who gave up at the time limit is not a "typical" time
        rows.append({"Task": task, "Completed": int(done[task].sum()), "Testers": len(done),
                     "Rate": done[task].mean(), "Median time (s)": times[done[task]].median()})
    return pd.DataFrame(rows).set_index("Task")


def verdict(ok):
    return "PASS" if ok else "BELOW TARGET"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("path", nargs="?", default=DEFAULT_FILE, help="filled UAT results CSV")
    path = parser.parse_args().path

    df, done = load_results(path)
    print(f"UAT results from {path}: {len(df)} testers\n")

    scores = category_scores(df)
    print(f"Mean score per category (1 = strongly disagree, 5 = strongly agree; target >= {TARGET_SCORE})")
    for name, r in scores.iterrows():
        print(f"  {name:<27} {r['Mean']:.2f}  (SD {r['SD']:.2f}, {r['Answers']:.0f} answers)  "
              f"{verdict(r['Mean'] >= TARGET_SCORE)}")

    tasks = task_summary(df, done)
    print(f"\nTask completion (target per task >= {TARGET_TASK_COMPLETION:.0%})")
    for task, r in tasks.iterrows():
        time = "-" if pd.isna(r["Median time (s)"]) else f"{r['Median time (s)']:.0f} s"
        print(f"  {task:<4} {r['Rate']:>5.0%}  ({r['Completed']:.0f}/{r['Testers']:.0f})  median time {time:>6}  "
              f"{verdict(r['Rate'] >= TARGET_TASK_COMPLETION)}")

    overall = done.to_numpy().mean()
    print(f"\nOverall task completion rate: {overall:.1%} ({done.to_numpy().sum()}/{done.size}), "
          f"target >= {TARGET_COMPLETION:.0%}: {verdict(overall >= TARGET_COMPLETION)}")
    # The plan requires every tester to understand the data is synthetic (task T2)
    print(f"T2 (synthetic data understood) by every tester: {verdict(done['T2'].all())}")


if __name__ == "__main__":
    main()
