"""Shared settings and small readers for the notebooks in code/."""
import hashlib
import io
import re
import zipfile
from pathlib import Path

import pandas as pd

SEED = 42
ROOT = Path(__file__).resolve().parents[1]
DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"
FIGURES = ROOT / "figures"
TABLES = ROOT / "tables"

# sample window of the project: 1963Q1 to 2026Q3
SAMPLE_START = "1963-01-01"
SAMPLE_END = "2026-09-30"


def read_fred_csv(path):
    """Read a FRED csv as a Series indexed by date. Blank or '.' values become NaN."""
    df = pd.read_csv(path, na_values=["."], parse_dates=[0], index_col=0)
    s = pd.to_numeric(df.iloc[:, 0], errors="coerce")
    s.index.name = "date"
    return s


def read_french_daily(path):
    """Read the daily Fama/French 3-factor zip. Values are in percent; -99.99 and -999 become NaN.

    Columns: mkt_rf (market return minus risk-free rate), smb, hml, rf.
    """
    with zipfile.ZipFile(path) as z:
        text = z.read(z.namelist()[0]).decode("latin-1")
    lines = text.splitlines()
    # the data start after the header line ",Mkt-RF,SMB,HML,RF" and stop at the first non-data line
    start = next(i for i, line in enumerate(lines)
                 if line.strip().startswith(",") and "Mkt-RF" in line)
    rows = []
    for line in lines[start + 1:]:
        if re.match(r"^\s*\d{8}\s*,", line):
            rows.append(line)
        elif rows:
            break
    df = pd.read_csv(io.StringIO("\n".join(rows)), header=None,
                     names=["date", "mkt_rf", "smb", "hml", "rf"],
                     na_values=[-99.99, -999])
    df["date"] = pd.to_datetime(df["date"].astype(str).str.strip(), format="%Y%m%d")
    return df.set_index("date")


def window_hash(obj, end=SAMPLE_END):
    """Short fingerprint of the numbers up to `end`.

    Used to notice when a later re-download has revised values inside the sample window.
    """
    part = obj.loc[:end]
    part = part.dropna(how="all") if isinstance(part, pd.DataFrame) else part.dropna()
    return hashlib.sha256(part.round(8).to_csv().encode()).hexdigest()[:16]