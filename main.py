"""Run the whole project: python main.py

python main.py --only 3   runs one stage (1 data, 2 clean, 3 model, 4 figures)
python main.py --main     prints only the main results table, without running anything
python main.py --show     prints all saved results of all stages, without running anything
After each stage the results it saved are printed. A full run ends with the running time of each
stage and the main results table.
"""
import argparse
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
CODE = ROOT / "code"
DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"
TABLES = ROOT / "tables"
FIGURES = ROOT / "figures"

STAGES = {1: "01_get_data.py", 2: "02_clean.ipynb", 3: "03_model.ipynb", 4: "04_figures.ipynb"}

pd.set_option("display.width", 220)
pd.set_option("display.max_columns", 40)
pd.set_option("display.max_colwidth", 60)

# stage 3: the results files written by 03_model.ipynb, with a short title each
STAGE3_FILES = [
    ("results_baseline", "Baseline predictors: persistence and the three first models"),
    ("results_settings", "Settings chosen on the development period"),
    ("results_more_trees", "Random forest and boosted trees"),
    ("results_sets", "Predictor sets added to the baseline"),
    ("results_energy", "Energy inflation: with minus without"),
    ("results_windows", "Training window length"),
    ("results_rolling", "Rolling windows against the expanding window"),
    ("results_hybrid", "Hybrid rule"),
    ("results_margins", "Hybrid margin chosen on development"),
    ("results_5y", "5-year yield instead of the 10-year yield"),
    ("results_pca_explained", "Variance explained by the principal components"),
    ("results_pca_grid", "Number of components, development accuracy"),
    ("results_pca", "Principal components as predictors"),
    ("results_turning", "Sign changes called and false alarms"),
    ("results_more_trees_turning", "Sign changes called and false alarms, all tree models"),
    ("results_hybrid_turning", "Sign changes called and false alarms, hybrid rule"),
    ("results_calls", "Share of quarters called positive"),
    ("results_noise", "Accuracy by size of the next correlation"),
    ("results_eras", "Accuracy by era"),
    ("results_logit_coefficients", "Logistic regression by era, standardised coefficients"),
    ("results_cross_era", "Models fitted on one era, tested on another"),
    ("results_flips_2022", "Sign changes since 2022"),
    ("results_level", "Forecasts of the size of the correlation"),
    ("results_level_grid", "Size forecasts, settings grid"),
    ("results_level_quiet", "Size forecasts in quiet quarters"),
]


def show_table(path, title):
    print(f"\n--- {title} ({path.name}) ---")
    print(pd.read_csv(path).round(4).to_string(index=False))


def show_stage1():
    print("\n--- Raw files (data/raw/metadata.csv) ---")
    path = DATA_RAW / "metadata.csv"
    if path.exists():
        meta = pd.read_csv(path)
        print(meta[["series", "description", "first", "last", "n_obs", "n_missing", "retrieved"]].to_string(index=False))


def show_stage2():
    q = pd.read_csv(DATA_PROCESSED / "quarterly.csv")
    print("\n--- Quarterly table (data/processed/quarterly.csv) ---")
    print(f"{len(q)} labelled quarters, {q.shape[1]} columns, share of positive next signs "
          f"{q['next_sign'].mean():.3f}, missing values {int(q.isna().sum().sum())}")
    print(q.iloc[:, :8].to_string(index=False, max_rows=14))
    show_table(DATA_PROCESSED / "feature_dictionary.csv", "Predictors")


def show_stage3():
    for name, title in STAGE3_FILES:
        path = DATA_PROCESSED / f"{name}.csv"
        if path.exists():
            show_table(path, title)


def show_stage4():
    for path in sorted(TABLES.glob("t*.csv")):
        show_table(path, f"Table {path.stem}")
    print("\n--- Figures written to figures/ ---")
    for path in sorted(FIGURES.glob("*.pdf")):
        print(path.name)


SHOW = {1: show_stage1, 2: show_stage2, 3: show_stage3, 4: show_stage4}


def show_main_results():
    """The central table of the paper (Table 3): accuracy of every model and its gap to persistence."""
    print("\n" + "=" * 78)
    print("MAIN RESULTS: accuracy of the sign forecasts and gap to persistence (model minus persistence)")
    print("95% block-bootstrap intervals in brackets; dev = 148 quarters (1985Q1-2021Q4), hold-out = 19 quarters (2022Q1-2026Q3)")
    print("=" * 78)
    print(pd.read_csv(TABLES / "t3_main_results.csv").fillna("").to_string(index=False))


def run(stage, outdir):
    path = CODE / STAGES[stage]
    if path.suffix == ".py":
        cmd = [sys.executable, str(path)]
    else:
        # run the notebook top to bottom in a fresh kernel; the executed copy goes to a temporary folder
        cmd = [sys.executable, "-m", "nbconvert", "--to", "notebook", "--execute",
               "--ExecutePreprocessor.timeout=-1", "--output-dir", outdir, str(path)]
    subprocess.run(cmd, cwd=CODE, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", type=int, choices=sorted(STAGES), help="run only this stage")
    parser.add_argument("--show", action="store_true", help="print all saved results and exit")
    parser.add_argument("--main", action="store_true", help="print only the main results table and exit")
    args = parser.parse_args()

    if args.main:
        show_main_results()
        return
    if args.show:
        for stage in STAGES:
            print(f"\n=== results of stage {stage}: {STAGES[stage]} ===")
            SHOW[stage]()
        return

    times = {}
    with tempfile.TemporaryDirectory() as outdir:
        for stage in ([args.only] if args.only else list(STAGES)):
            print(f"\n=== stage {stage}: {STAGES[stage]} ===", flush=True)
            start = time.time()
            run(stage, outdir)
            times[stage] = (time.time() - start) / 60
            print(f"=== stage {stage} finished in {times[stage]:.1f} min ===", flush=True)
            print(f"\n=== results of stage {stage} ===")
            SHOW[stage]()

    print("\nRunning time per stage:")
    for stage, minutes in times.items():
        print(f"  {STAGES[stage]:<18}{minutes:5.1f} min")
    print(f"  {'total':<18}{sum(times.values()):5.1f} min")
    if not args.only:
        show_main_results()


if __name__ == "__main__":
    main()