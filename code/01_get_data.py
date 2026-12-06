"""Stage 1: get the raw data.

Downloads every raw series the project uses and keeps an untouched copy in data/raw/.
Nothing is cleaned or merged here; that is 02_clean.

    python code/01_get_data.py             downloads only the files that are missing
    python code/01_get_data.py --refresh   downloads everything again
"""
import hashlib
import sys
import time
from datetime import datetime, timezone

import pandas as pd
import requests

import helpers

T0 = time.time()
REFRESH = "--refresh" in sys.argv   # new observations and revisions would then change the data
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; ADA-course-project; HEC Lausanne, academic use)"}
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
