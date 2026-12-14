# Local AutoML Studio

![Optimization terminal](screen.png)

Start with Iris or load a CSV, JSON records array or first XLSX worksheet. Set the target before profiling. Choose a task and a compatible metric. Profiles supply editable trial/time budgets (6/45 s, 14/120 s or 40/600 s). Run search. Sort by CV, time, dispersion, last-fold batch latency or serialized last-fold bytes. Batch prediction uses the latest in-memory winner with matching CSV headers. Download predictions via History. To reuse a trusted local export, put pipeline.skops and predict.py together and run python predict.py new.csv. No uploaded models are loaded.

```mermaid
flowchart LR
 Data --> Development --> Folds --> Preprocessing --> Candidates --> Selection --> Refit --> Evaluation
 Data --> Holdout --> Evaluation
```

Auto uses stratification for classification and shuffled K-fold for regression. Auto task inference uses target type and cardinality. Override it when appropriate. Group mode holds groups out and drops their identifier. Time mode requires sorted rows, uses a trailing holdout and expanding folds. Each fold fits its own imputation, encoding, scaling and constant removal. Never include post-outcome information. Scores are maximized including negative RMSE. The final 20% is evaluated only after selection. The three highest CV pipelines also form an unweighted soft vote or average. It can underperform the best single pipeline.

## Search space and CPU results

Two reference runs (Dummy, first family with h=1), then Optuna TPE, random or grid. Optional median pruning between folds. h in {1,2,3,5} sets logistic C or Ridge alpha, tree depth 2h, forest or extra trees depth 3h (40 trees), KNN neighbors h+2 or boosting stages 20h. Search crosses mean/median, standard/robust and capped one-hot/ordinal. Class weighting applies to logistic and tree/forest families.

[All 28 trials](benchmark.json) with seed 42, 3 folds. On Iris, dummy / default / selected macro F1 were 0.167 / 0.933 / 0.967. On Diabetes, RMSE was 73.22 / 53.78 / 53.74. The small gain over Ridge may be split-specific. Ensemble RMSE was slightly worse at 53.75.

Budgets are cooperative checks between fits. Leave memory headroom. No stacking, threshold tuning, Parquet, ONNX or automatic replay. Export support depends on skops type support. Inspect unknown types before trusting any artifact.

## Installation and use

Download the Windows x64 ZIP from Releases. Extract completely to a short writable path such as C:\Studios. Run the named executable, keep its console open and use the browser tab. The first launch may take a minute. No pip, Node.js or cloud service is needed. Exit shuts down the session after training has stopped. Tested on Windows 11 x64, Windows 10 unverified.

## Architecture

The .NET Framework launcher starts the bundled Python interpreter. studio.py serves a single static HTML client on a random loopback port. A worker runs engine.py, with cooperative cancellation and JSON experiment storage under runs/. Use History & export for raw configuration, reports and artifacts. CPU and resident RAM are sampled on request. Timing depends on warm-up and concurrent workloads.

## Development

Use Python 3.11 x64. Install requirements.txt with pip (add --extra-index-url https://download.pytorch.org/whl/cpu for CPU torch). Run python test.py for benchmarks or python studio.py for local use. The browser uses plain JavaScript with no compile step. For packaging use the official Python 3.11.9 Windows x64 embeddable ZIP. Keep the original as py.zip in the extracted runtime, enable import site in python311._pth, bootstrap pip and install the pinned dependencies there. From this directory run ./build.ps1 C:\path\to\runtime\python.exe in PowerShell. Run smoke.py using a separate Python with Playwright and Microsoft Edge installed, passing the extracted portable directory as argument. See SECURITY.md and THIRD_PARTY.md.
