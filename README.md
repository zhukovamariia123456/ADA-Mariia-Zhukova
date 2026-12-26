# Predicting U.S. Stock-Treasury Comovement Using Macroeconomic Indicators

Advanced Data Analytics, HEC Lausanne, autumn 2026. Author: Mariia Zhukova.

## What this project does

Stocks and 10-year Treasuries sometimes move together and sometimes offset each other. For each quarter I compute the correlation between the daily market return and the daily bond return (minus the change in the 10-year yield), and I try to predict the sign of next quarter's correlation from macroeconomic conditions known at the end of this quarter. A persistence benchmark ("next quarter has the same sign as this one") is compared with a decision tree, bagged trees, a random forest and boosted trees, in a walk-forward design that respects publication lags. The sample covers 1963Q1 to 2026Q3, and the last 19 quarters (2022Q1 to 2026Q3) are kept as a hold-out. The project also tests whether energy inflation adds information beyond core inflation, checks the 5-year yield instead of the 10-year, forecasts the size of the correlation as well as its sign, and tries principal components of the predictors.

The paper is `ADA_Mariia_Zhukova.pdf` in the project root and the recording is https://drive.google.com/drive/folders/16KGJhQ3thy7xsEHBpV6oveRoWOpWF4Q3?usp=sharing. Everybody with a link should be able to access it. 

## Quick start

You need Python 3.12, git and curl. An internet connection is needed to install the packages and for stage 1 (the download). From an empty folder:

```
git clone https://github.com/zhukovamariia123456/ADA-Mariia-Zhukova.git
cd ADA-Mariia-Zhukova
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

On Windows the activation command is `.venv\Scripts\activate`.

`main.py` runs the four stages below in order. After each stage it prints the result tables that the stage saved, and at the end it prints the running time of each stage and the main results table of the paper (accuracy of every model and its gap to persistence, with 95% intervals). The full run takes about 17 minutes, almost all of it in stage 3, during which the terminal shows nothing new.

To see the results without running anything, the files in `data/processed/` and `tables/` are already in the repository:

```
python main.py --main
python main.py --show
```

`--main` prints only the main results table and `--show` prints all saved results of all stages.

## Install

Python 3.12 (the course Nuvolos JupyterLab, where everything was run). From the project folder:

```
pip install -r requirements.txt
```

The analysis uses numpy, pandas, scikit-learn, matplotlib and scipy. `nbconvert` and `ipykernel` are listed only so that `main.py` can run the notebooks. No API key or account is needed. Stage 1 downloads with `curl`, which comes with Linux, macOS and Windows 10 and later.

## Run, in this order

All code is in `code/`. Each stage saves what the next one needs, and each notebook runs from top to bottom in a freshly started kernel ("Restart Kernel and Run All Cells" in JupyterLab).

1. `python code/01_get_data.py` downloads the raw series into `data/raw/`. It only downloads files that are missing, so a fresh clone fetches the five files that are not in the repository (see Data sources). It needs an internet connection. `--refresh` downloads everything again, which would bring in newer observations and revisions and change the numbers.
2. `code/02_clean.ipynb` builds the daily correlations, the predictors with their publication lags, and the targets. It saves `data/processed/quarterly.csv` and the feature dictionary.
3. `code/03_model.ipynb` runs all forecasts and robustness checks (parts A to J) and saves the forecasts and result tables in `data/processed/`.
4. `code/04_figures.ipynb` reads only the files in `data/processed/` and writes the figures to `figures/` (pdf and png) and the tables to `tables/` (csv and LaTeX).

`code/helpers.py` holds the paths, the random seed (42) and the file readers that more than one stage uses.

Each stage can also be run on its own through `main.py`:

```
python main.py --only 1
python main.py --only 2
python main.py --only 3
python main.py --only 4
```

Stages 3 and 4 can be run straight after cloning, because the processed files are in the repository. Stages 1 and 2 are only needed to rebuild those files from the raw data, and stage 2 needs the five files that stage 1 downloads.

## Running time and resources

Everything ran in the course Nuvolos workspace, with no other hardware. Times are from one full `python main.py` run there:

- `01_get_data.py`: 0.0 minutes (the raw files were already downloaded; a fresh clone downloads five files)
- `02_clean.ipynb`: 0.1 minutes
- `03_model.ipynb`: 16.4 minutes. This is the long one: walk-forward fits of the tree models for 167 forecast quarters, with a block bootstrap for the intervals.
- `04_figures.ipynb`: 0.2 minutes
- total: 16.7 minutes

Nothing beyond the provided workspace is needed. The internet is used only to install the packages and to download the raw data in stage 1.

Results are fixed by the random seed (42), so a second run should reproduce the saved numbers. After a run, `git status` shows whether any file in `data/processed/` or `tables/` has changed.

## What it produces

- `data/processed/`: the quarterly table, all forecasts (`predictions.csv`, `level_predictions.csv`) and one `results_*.csv` per analysis.
- `figures/`: 12 figures, each as pdf and png.
- `tables/`: 8 tables, each as csv and as a LaTeX file.

Every figure and table in the paper comes from `04_figures.ipynb`. The tables are the LaTeX files in `tables/`, included in the paper as they are.

## Folder layout

```
main.py             runs the four stages and prints the results
requirements.txt    packages needed to run the code
paper.pdf           the paper
code/               01_get_data.py, 02_clean.ipynb, 03_model.ipynb, 04_figures.ipynb, helpers.py
data/raw/           raw series (18 files are included, 5 are downloaded by stage 1)
data/processed/     quarterly table, forecasts and result tables
figures/            the 12 figures
tables/             the 8 tables
```

## Data sources

All series were downloaded on 11 December 2026. `data/raw/metadata.csv` lists each series with its source, URL, first and last date, number of observations and a checksum.

- **FRED (Federal Reserve Bank of St. Louis).** Treasury yields (DGS10, DGS5, DGS1, GS10, GS1, TB3MS), federal funds rate, consumer and producer prices (CPILFESL, CPIENGSL, CPIAUCSL, PCEPILFE, PPIACO), industrial production, payrolls, unemployment, real GDP, housing starts and M2. These are produced by US government agencies (Federal Reserve Board, BLS, BEA, Census Bureau), and the 18 raw files are included in `data/raw/`.
- **Series that are not included in the repository,** because their source asks for citation or does not allow copying: WTI oil price (WTISPLC, St. Louis Fed), Moody's Baa and Aaa corporate bond yields (BAA, AAA) and the NBER recession indicator (USREC). `01_get_data.py` downloads them from FRED. They are listed in `.gitignore`.
- **Kenneth R. French Data Library,** Fama/French 3 Factors [Daily]. This is where the daily market return (Mkt-RF plus RF) comes from. The data are copyrighted by Fama and French, so the zip file is not included and is downloaded by `01_get_data.py`.

### Licence statement

The data that are not in the repository, and the terms recorded for each in `data/raw/metadata.csv`, are:

- WTI oil price (WTISPLC): St. Louis Fed, copyrighted, citation required.
- Moody's Baa and Aaa yields (BAA, AAA): Moody's, copyrighted, may not be copied.
- NBER recession indicator (USREC): NBER via the St. Louis Fed, copyrighted, citation required.
- Fama/French daily factors: Kenneth R. French Data Library, copyright Fama and French.

I do not redistribute these data. Anyone who runs the code downloads them directly from the original sources and should follow the terms of those sources. The processed tables in `data/processed/` contain quantities derived from them (quarterly correlations, growth rates and model forecasts), not the original series. The FRED series that are included come from US government agencies.

Cleaning is described in the paper (section on the data set) and in the comments of `02_clean.ipynb`.