"""Stage 1: get the raw data.

Downloads every raw series the project uses and keeps an untouched copy in data/raw/.
Nothing is cleaned or merged here; that is 02_clean.

    python code/01_get_data.py             downloads only the files that are missing
    python code/01_get_data.py --refresh   downloads everything again
"""
import hashlib
import subprocess
import sys
import time
from datetime import datetime, timezone

import pandas as pd

import helpers

T0 = time.time()
REFRESH = "--refresh" in sys.argv   # new observations and revisions would then change the data
helpers.DATA_RAW.mkdir(parents=True, exist_ok=True)
print("python", sys.version.split()[0], "| pandas", pd.__version__)

# ---------------------------------------------------------------- 1. what we download
# One row per file. The daily series build the quarterly stock-bond correlation (about 60 days
# per quarter); the monthly and quarterly series are predictors, aggregated to quarters in 02_clean.
# last column: may the raw file go into Git? Only US government series (public domain) may.
rows = [
    # id,        frequency,   block,       description,                                       source,  commit
    # --- yields (daily)
    ("DGS10",    "daily",     "yields",    "10-year Treasury yield, % (bond leg of the target)", "Federal Reserve Board", True),
    ("DGS5",     "daily",     "yields",    "5-year Treasury yield, % (robustness)",              "Federal Reserve Board", True),
    ("DGS1",     "daily",     "yields",    "1-year Treasury yield, % (term slope)",              "Federal Reserve Board", True),
    # --- inflation
    ("CPILFESL", "monthly",   "inflation", "Core CPI (excl. food and energy), SA index",         "BLS", True),
    ("CPIENGSL", "monthly",   "inflation", "CPI energy, SA index",                               "BLS", True),
    ("CPIAUCSL", "monthly",   "inflation", "CPI all items, SA index",                            "BLS", True),
    ("PCEPILFE", "monthly",   "inflation", "Core PCE price index, SA",                           "BEA", True),
    ("PPIACO",   "monthly",   "inflation", "PPI all commodities, NSA index",                     "BLS", True),
    ("WTISPLC",  "monthly",   "inflation", "WTI crude oil spot price, USD per barrel",           "St. Louis Fed (copyrighted, citation required)", False),
    # --- activity
    ("INDPRO",   "monthly",   "activity",  "Industrial production index, SA",                    "Federal Reserve Board", True),
    ("PAYEMS",   "monthly",   "activity",  "Nonfarm payrolls, thousands, SA",                    "BLS", True),
    ("UNRATE",   "monthly",   "activity",  "Unemployment rate, %, SA",                           "BLS", True),
    ("GDPC1",    "quarterly", "activity",  "Real GDP, SA annual rate",                           "BEA", True),
    ("HOUST",    "monthly",   "activity",  "Housing starts, thousands, SA annual rate",          "Census Bureau", True),
    # --- policy rate, short rates, money
    ("FEDFUNDS", "monthly",   "policy",    "Effective federal funds rate, % (monthly average)",  "Federal Reserve Board", True),
    ("GS10",     "monthly",   "policy",    "10-year Treasury yield, % (monthly average)",        "Federal Reserve Board", True),
    ("GS1",      "monthly",   "policy",    "1-year Treasury yield, % (monthly average)",         "Federal Reserve Board", True),
    ("TB3MS",    "monthly",   "policy",    "3-month Treasury bill rate, % (monthly average)",    "Federal Reserve Board", True),
    ("M2SL",     "monthly",   "policy",    "M2 money stock, SA, billions of USD",                "Federal Reserve Board", True),
    # --- credit
    ("BAA",      "monthly",   "credit",    "Moody's Baa corporate bond yield, %",                "Moody's (copyrighted, may not be copied)", False),
    ("AAA",      "monthly",   "credit",    "Moody's Aaa corporate bond yield, %",                "Moody's (copyrighted, may not be copied)", False),
    # --- reference only (plots and error analysis)
    ("USREC",    "monthly",   "reference", "NBER recession indicator, 1 = recession",            "NBER via St. Louis Fed (copyrighted, citation required)", False),
]
catalog = pd.DataFrame(rows, columns=["series", "frequency", "block", "description", "source", "commit"])

FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}"
FRENCH_URL = ("https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
              "F-F_Research_Data_Factors_daily_CSV.zip")

# the Fama/French file goes into the same table so every file is handled the same way
french = {"series": "FF3_DAILY", "frequency": "daily", "block": "stocks",
          "description": "Fama/French 3 factors and risk-free rate, daily, % (Mkt-RF = excess market return)",
          "source": "Kenneth R. French Data Library (copyright Fama and French)", "commit": False}
catalog = pd.concat([catalog, pd.DataFrame([french])], ignore_index=True)
catalog["commit"] = catalog["commit"].astype(bool)

is_french = catalog["series"] == "FF3_DAILY"
catalog["url"] = [FRENCH_URL if f else FRED_URL.format(s) for s, f in zip(catalog["series"], is_french)]
catalog["file"] = ["french_ff3_daily.zip" if f else f"fred_{s.lower()}.csv" for s, f in zip(catalog["series"], is_french)]
catalog["path"] = [helpers.DATA_RAW / name for name in catalog["file"]]
path_of = dict(zip(catalog["series"], catalog["path"]))
print(len(catalog), "files:", int(catalog["commit"].sum()), "go into Git,", int((~catalog["commit"]).sum()), "are download-only")

# ---------------------------------------------------------------- 2. download what is missing
META = helpers.DATA_RAW / "metadata.csv"
# the metadata table of the previous run: we keep its retrieval dates and compare fingerprints with it
old = pd.read_csv(META) if META.exists() else pd.DataFrame(columns=["series", "retrieved", "window_sha256"])
retrieved = dict(zip(old["series"], old["retrieved"]))


def download(url, path, tries=3):
    """Fetch url with curl and save it to path. Tries a few times and refuses web pages."""
    for attempt in range(1, tries + 1):
        try:
            done = subprocess.run(["curl", "-sS", "-L", "--fail", "-m", "60", "-o", str(path), url],
                                  capture_output=True, text=True)
            if done.returncode != 0:
                raise RuntimeError(done.stderr.strip() or f"curl exit code {done.returncode}")
            if b"<html" in path.read_bytes()[:500].lower():
                raise ValueError("got a web page instead of data")
            return
        except Exception as err:
            path.unlink(missing_ok=True)   # never keep a half-written or wrong file
            if attempt == tries:
                raise
            print(f"   retry {attempt} for {path.name}: {err}")
            time.sleep(5 * attempt)


failed = []
for row in catalog.itertuples():
    if REFRESH or not row.path.exists():
        try:
            download(row.url, row.path)
            retrieved[row.series] = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            print("downloaded:", row.series)
            time.sleep(0.5)   # be polite to the servers
        except Exception as err:
            failed.append(row.series)
            print(f"FAILED:     {row.series} ({err})")
            if len(failed) >= 3:   # probably no internet or blocked: do not keep waiting
                print("Stopping after 3 failures.")
                break
    else:
        print("kept:      ", row.series)
if failed:
    sys.exit(f"Could not download {failed}. Check the internet connection and run the script again.")
# ---------------------------------------------------------------- 3. keep licensed files out of Git
# Moody's forbids copying its yields and the French library states no terms of use, so these files
# are added to .gitignore and re-downloaded on every fresh clone (Requirement 4.15).
no_commit = [f"data/raw/{name}" for name in catalog.loc[~catalog["commit"], "file"]]
gitignore = helpers.ROOT / ".gitignore"
text = gitignore.read_text() if gitignore.exists() else ""
missing = [p for p in no_commit if p not in text.splitlines()]
if missing:
    with gitignore.open("a") as f:
        f.write("\n# raw files we may not redistribute; code/01_get_data.py downloads them again\n")
        f.write("\n".join(missing) + "\n")
print("added to .gitignore:" if missing else "already in .gitignore:", *no_commit, sep="\n  ")


# ---------------------------------------------------------------- 4. metadata
# One row per file: source, coverage, retrieval date and two fingerprints. window_sha256 covers only
# the values up to the sample end, so a re-download that revised old numbers is noticed.
records = []
for row in catalog.itertuples():
    if row.series == "FF3_DAILY":
        data = helpers.read_french_daily(row.path)
        window = data[["mkt_rf", "rf"]]            # the two columns the project uses
    else:
        data = helpers.read_fred_csv(row.path)
        window = data
    assert data.index.is_monotonic_increasing and data.index.is_unique, f"{row.series}: dates are not sorted or not unique"
    valid = data.dropna(how="all") if isinstance(data, pd.DataFrame) else data.dropna()
    records.append({
        "series": row.series, "description": row.description, "block": row.block,
        "frequency": row.frequency, "source": row.source, "url": row.url,
        "committed": row.commit, "file": row.file,
        "first": valid.index.min().date(), "last": valid.index.max().date(),
        "n_obs": len(valid), "n_missing": int(data.isna().sum().sum()),
        "retrieved": retrieved.get(row.series, "unknown"),
        "sha256": hashlib.sha256(row.path.read_bytes()).hexdigest()[:16],
        "window_sha256": helpers.window_hash(window),
    })
metadata = pd.DataFrame(records)

# did anything inside the sample window change since the last run?
before = dict(zip(old["series"], old["window_sha256"]))
changed = [s for s, h in zip(metadata["series"], metadata["window_sha256"]) if s in before and before[s] != h]
print("\nvalues inside the sample window changed since the last run for:", changed or "none")

metadata.to_csv(META, index=False)
print(metadata[["series", "frequency", "first", "last", "n_obs", "n_missing", "retrieved"]].to_string(index=False))

# ---------------------------------------------------------------- 5. checks
print("\nchecks")
# 1) the series the model needs must reach back to the start of 1963
needed = ["DGS10", "DGS1", "CPILFESL", "CPIENGSL", "INDPRO", "FEDFUNDS"]
firsts = metadata.set_index("series")["first"]
late = {s: str(firsts[s]) for s in needed if pd.Timestamp(firsts[s]) > pd.Timestamp("1963-01-31")}
if late:
    sys.exit(f"These series start too late: {late}")

# 2) gaps in monthly and quarterly series (handled in 02_clean, only reported here)
for row in catalog[catalog["frequency"] != "daily"].itertuples():
    s = helpers.read_fred_csv(row.path)
    gaps = [d.strftime("%Y-%m") for d in s[s.isna()].index]
    if gaps:
        print(f"gap: {row.series} has no value for {gaps}")

# 3) how far does the daily stock file go?
ff = helpers.read_french_daily(path_of["FF3_DAILY"])
print("Fama/French daily file ends on", ff.index.max().date())
if ff.index.max() < pd.Timestamp(helpers.SAMPLE_END):
    print("NOTE: 2026Q3 is incomplete in this file; decide in 02_clean how to treat it")

# 4) days with both a stock return and a 10-year yield (about 60 per quarter are needed)
dgs10 = helpers.read_fred_csv(path_of["DGS10"])
win = slice(helpers.SAMPLE_START, helpers.SAMPLE_END)
both = ff.loc[win, "mkt_rf"].dropna().index.intersection(dgs10.loc[win].dropna().index)
n_quarters = len(pd.period_range(helpers.SAMPLE_START, helpers.SAMPLE_END, freq="Q"))
print(f"{len(both)} days with both series over {n_quarters} quarters = {len(both) / n_quarters:.1f} days per quarter")
print(f"\nAll checks passed. Done in {time.time() - T0:.0f} seconds.")

