# WQSurrogateModels

[![License](https://img.shields.io/badge/license-Apache_2.0-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%2B-green.svg)](https://www.python.org)
[![PyPI](https://img.shields.io/pypi/v/wqsurrogatemodels?logo=pypi&label=PyPI)](https://pypi.org/project/wqsurrogatemodels/)
[![CI](https://github.com/KageRyo/WQSurrogateModels/actions/workflows/ci.yml/badge.svg)](https://github.com/KageRyo/WQSurrogateModels/actions/workflows/ci.yml)

WQSurrogateModels is a FastAPI backend for WQI5-based water quality assessment. It provides a direct WQI5 formula baseline, surrogate regression models, API endpoints, and scripts for reproducing the experiments.

## Quick Start

You need Git and either [uv](https://docs.astral.sh/uv/getting-started/installation/) or Docker Compose. The default `direct_wqi5` model needs no dataset and no trained model.

```bash
git clone https://github.com/KageRyo/WQSurrogateModels.git
cd WQSurrogateModels
cp .env.example .env
```

Start the API with uv:

```bash
uv sync
uv run python main.py
```

Or start it with Docker Compose:

```bash
mkdir -p data
docker compose up -d --build
```

Then send one sample from another terminal. `DO` is the saturation percentage, not mg/L.

```bash
curl http://localhost:8001/api/v2/assessment \
  -H 'Content-Type: application/json' \
  -d '{"DO": 96.2, "BOD": 1.5, "NH3N": 0.22, "EC": 171, "SS": 2.6}'
```

Response, formatted here for reading (`latency_ms` varies):

```json
{
  "score": 89.542,
  "category": "Excellent",
  "rating_range": "85 < WQI5 ≤ 100",
  "model_type": "direct_wqi5",
  "latency_ms": 0.079,
  "assessment": {
    "DO": "Good",
    "BOD": "Good",
    "NH3N": "Fair",
    "EC": "Good",
    "SS": "Good"
  },
  "warnings": []
}
```

Interactive API documentation is at <http://localhost:8001/docs>. Stop the containers with `docker compose down`.

Run the tests:

```bash
uv sync --extra dev
uv run pytest
```

## Architecture

```mermaid
flowchart LR
    client["WaterMirror or another HTTP client"] -->|"JSON or CSV"| api["FastAPI /api/v2"]
    api --> validate{"Input valid?"}
    validate -->|no| error["400 or 422 error"]
    validate -->|yes| select{"model_type"}
    select -->|direct_wqi5| formula["WQI5 formula"]
    select -->|"lr, mpr, svm, rf, xgboost, lightgbm"| check{"Local artifact matches the manifest: SHA-256 and package versions?"}
    check -->|no| unavailable["503 model_unavailable"]
    check -->|yes| surrogate["Surrogate model, loaded once"]
    formula --> result["Score, category, indicator ratings, range warnings"]
    surrogate --> result
    result --> client
```

## Relationship with the Companion Repository

This project is part of a two-repository system:

- [WaterMirror](https://github.com/KageRyo/WaterMirror): cross-platform mobile frontend for data entry, CSV upload, and result visualization
- `WQSurrogateModels`: FastAPI backend and reproducibility repository for WQI5-based current-state water quality assessment

[WaterMirror](https://github.com/KageRyo/WaterMirror) depends on the API contract exposed by this repository. `WQSurrogateModels` can also be used independently through `curl`, Postman, or custom scripts.

## What This Repository Does

- serves a FastAPI backend for WQI5 assessment
- supports a `direct_wqi5` formula baseline
- supports surrogate regression models: `lr`, `mpr`, `svm`, `rf`, `xgboost`, `lightgbm`
- provides reproducibility scripts and experiment configuration
- keeps compatibility with legacy endpoints while treating `/api/v2/*` as the primary contract

## Terminology

- `direct_wqi5`: computes the WQI5 score directly from the documented formula.
- `surrogate model`: a regression model trained to approximate WQI5 scores from the same five indicators.
- `complete-input model`: a model that requires all five indicators: `DO`, `BOD`, `NH3N`, `EC`, and `SS`.
- `missing-indicator experiment`: an experiment that evaluates model behavior when one or more indicators are unavailable. Complete-input artifacts are not incomplete-input models.
- `107-window stress test`: a repository-specific synthetic perturbation analysis over consecutive external hold-out windows. It is not cross-validation.

## Configuration

The API reads `.env` once at startup. An invalid value, such as a non-integer `API_PORT` or an unknown `DEFAULT_MODEL`, stops the startup with a message that names the variable. The most used variables are:

| Variable | Default | Purpose |
| --- | --- | --- |
| `DEFAULT_MODEL` | `direct_wqi5` | Model for CSV uploads that do not name one, and the model that readiness checks |
| `API_HOST`, `API_PORT` | `0.0.0.0`, `8001` | Listening address |
| `AUTO_PORT` | `false` | If the port is taken, `false` stops with an error and `true` tries the next ports |
| `CORS_ALLOW_ORIGINS` | `*` | Comma-separated browser origins; list them outside local development |
| `DATASET_FILE` | `dataV1.csv` | Local dataset in `data/`, used only by the percentile and category endpoints |

See [Production Backend Deployment](docs/production-backend-deployment.md) for the Docker mounts and the remaining variables.

## Surrogate Model Libraries

The base install covers `direct_wqi5` and the scikit-learn models. XGBoost and LightGBM are optional:

```bash
uv sync --extra models
```

Without uv, use `pip install .` or `pip install ".[models]"` and then `python main.py`. Artifacts must be loaded with the exact library versions in [`models/production_model_manifest.json`](models/production_model_manifest.json); [Production Artifact and ARM64 Runtime](docs/edge-runtime.md) has the compatibility matrix. `uv.lock` is committed, so commit it together with any dependency change.

## Local Inference Artifacts

Research datasets and trained model binaries are not distributed through this
repository or its releases. They must be supplied locally under the applicable
data-access terms.

`models/production_model_manifest.json` contains metadata and expected local
paths only; it does not contain serialized model parameters or executable model
binaries. Each selected artifact has a SHA-256 digest, version, training seed,
feature schema, evaluation metadata, and runtime-compatibility notes. The
runtime verifies the checksum before loading a selected surrogate artifact.
Locally generated surrogate artifacts require all five indicators:

```text
DO, BOD, NH3N, EC, SS
```

Experiment bundles and serialized model artifacts remain in ignored local
directories.

## PyPI Package Scope

The PyPI distribution contains the installable `wqsurrogatemodels` runtime
package and project metadata only. Research datasets, serialized model binaries,
generated results, experiment configurations, reproducibility scripts, and
repository-only tests are excluded. See [PyPI Package Boundary](docs/pypi-package.md)
for the complete inclusion policy.

## API

The primary endpoints live under `/api/v2/*`; the [API reference](docs/api-reference.md) describes requests, responses and error codes. `GET /api/v2/models` shows which models are available. Asking for a surrogate model without its local artifact returns `503` with `model_unavailable`.

Legacy endpoints such as `POST /predict`, `POST /score/total/`, and `GET /status` still work but are deprecated.

## Documentation

User and API:

- [API Reference](docs/api-reference.md)
- [Data Availability](docs/data-availability.md)
- [Full-Stack Local Run](docs/fullstack-local-run.md)
- [Production Backend Deployment](docs/production-backend-deployment.md)
- [Jetson Nano CPU Deployment](docs/jetson-nano.md)
- [Jetson Nano Benchmark Results](docs/jetson-nano-benchmark.md)
- [RF Compression and ONNX Evaluation: Conclusions and Limitations](docs/edge-optimization-results.md)
- [ONNX Missing-input and Model-family Extension](docs/onnx-extension-evaluation.md)
- [Full Experiment Replay on ARM64](docs/jetson-experiment-replay.md)
- [WaterMirror Integration](docs/watermirror-integration.md)
- [PyPI Package Boundary](docs/pypi-package.md)
- [PyPI Release Process](docs/pypi-release.md)

Methodology:

- [WQI5 Formula](docs/wqi5-formula.md)
- [Data Preparation](docs/data_preparation.md)
- [Metrics](docs/metrics.md)
- [Model Hyperparameters](docs/model-hyperparameters.md)
- [Model Card](docs/model_card.md)
- [Limitations](docs/limitations.md)

Experiments and statistics:

- [Experiment Protocol](docs/experiment_protocol.md)
- [Sample-Size Experiments](docs/sample-size-experiments.md)
- [Missing-Indicator Experiments](docs/missing-indicator-robustness-experiments.md)
- [Missing-Indicator Core Experiments](docs/missing-indicator-core-experiments.md)
- [Statistical Analysis](docs/statistical-analysis.md)
- [Statistics Output Guide](statistics/README.md)

## Reproducibility

The following workflows require compatible local CSV inputs. The exact study
dataset is not distributed and cannot be reconstructed from this repository
alone. The instructions in [Data Preparation](docs/data_preparation.md)
describe how to prepare a schema-compatible local dataset from publicly
available monitoring data before configuring paths and running a workflow.

Run:

```bash
pip install -e ".[dev]"
python scripts/reproduce_results.py --config configs/experiment_config.yaml --output-dir results/verification_run
```

To run the full experiment with all supported model families, including
`xgboost` and `lightgbm`:

```bash
pip install -e ".[dev,models]"
python scripts/reproduce_results.py --config configs/experiment_config.yaml --output-dir results/verification_run
```

The script refuses to overwrite an existing results directory unless
`--overwrite` is passed explicitly.

### Training-Data-Volume Sensitivity

The sample-size experiment measures how training-data volume affects the six
learned surrogate models. It uses locally prepared subsets of `1,000`,
`5,000`, `10,000`, and `50,000` rows, with five stratified folds at each
setting. See [Sample-Size Experiments](docs/sample-size-experiments.md) for the
run commands and reported metrics.

Run the missing-indicator core experiments:

```bash
python scripts/run_missing_indicator_experiments.py \
  --config configs/missing_indicator_config.yaml \
  --output-dir results/missing_indicator_core_run \
  --compute-device gpu \
  --gpu-id 0
```

This workflow saves model artifacts, held-out predictions, summary metrics,
confidence intervals, paired tests, and stress-scenario summaries into the
selected output directory.

Run the missing-indicator workflow with single-indicator missing settings,
event-window stress testing, the 107-window stress test, and CPU-only timing
support:

```bash
python scripts/run_missing_indicator_robustness_experiments.py \
  --config configs/missing_indicator_robustness_config.yaml \
  --output-dir results/missing_indicator_robustness_run

python scripts/measure_missing_indicator_cpu_timing.py \
  --output-dir results/missing_indicator_robustness_run

python scripts/run_stress107_event_windows.py \
  --artifact-dir results/missing_indicator_robustness_run \
  --output-dir results/stress107_run

python scripts/export_missing_indicator_robustness_excel.py \
  --output-dir results/stress107_run
```

The 107-window stress test divides held-out data into `107` consecutive event
windows and applies 30%, 100%, and 300% synthetic
perturbations. The `stress107` filename prefix is repository-specific. It should
not be described as `107-fold cross-validation`; these are event locations, not
training-validation folds.

Prepare result tables and local inference artifacts from the
organized result bundle:

```bash
python scripts/prepare_statistics_outputs.py \
  --bundle-dir results/package \
  --complete-input-gpu-dir results/complete_input_gpu \
  --output-dir statistics/outputs \
  --update-production-model
```

The `--update-production-model` flag updates local inference artifacts and the
model artifact manifest.

Result-table outputs are written to:

- `statistics/outputs/complete_input_performance.csv`
- `statistics/outputs/missing_indicator_robustness.csv`
- `statistics/outputs/cpu_only_timing.csv`
- `statistics/outputs/stress107_summary.csv`
- `statistics/outputs/bootstrap_ci.csv`
- `statistics/outputs/paired_error_tests.csv`
- `statistics/outputs/sample_size_sensitivity.csv`
- `statistics/outputs/sample_size_metrics_by_fold.csv`

GPU and multicore CPU acceleration may be used to reproduce the
model-comparison experiments. CPU-only timing is reported separately as a rough
inference-time reference for constrained CPU environments.

Prepare the sample-size result tables from the consolidated local
sample-size run:

```bash
python scripts/prepare_sample_size_outputs.py \
  --metrics-dir results/sample_size_experiments/metrics \
  --output-dir statistics/outputs
```

### Local Results

Experiment outputs under `results/`, datasets under `data/`, and serialized
model artifacts are local-only files ignored by Git. Use a new output directory
for each run unless replacement is intentional.

### Reproducibility Hyperparameters

The table below describes the current reproducibility workflow.

| Model | Library | Preprocessing | Key Hyperparameters |
| --- | --- | --- | --- |
| `direct_wqi5` | formula baseline | none | direct WQI5 equation |
| `lr` | scikit-learn | mean imputation + standard scaling | default `LinearRegression()` |
| `mpr` | scikit-learn | mean imputation + polynomial features + standard scaling | `degree=2`, `include_bias=False` |
| `svm` | scikit-learn | mean imputation + standard scaling | `kernel=rbf`, `C=10.0`, `epsilon=0.1` |
| `rf` | scikit-learn | mean imputation | `n_estimators=300`, `random_state=0`, `n_jobs=-1` |
| `xgboost` | xgboost | mean imputation | `n_estimators=300`, `max_depth=6`, `learning_rate=0.05`, `subsample=0.9`, `colsample_bytree=0.9`, `random_state=0` |
| `lightgbm` | lightgbm | mean imputation | `n_estimators=300`, `learning_rate=0.05`, `random_state=0` |

Repeated validation uses stratified random splits over WQI5 categories with seeds `0, 1, 2, 3, 4`.

## Project Structure

- `data/`: ignored locally prepared datasets and subsets, excluded from the current repository tree
- `models/`: local inference manifest and artifact paths; trained model binaries are not distributed through this repository or its releases
- `src/wqsurrogatemodels/`: installable API and reusable backend package
- `scripts/`: reproducibility runners
- `configs/`: experiment settings
- `tests/`: pytest suite

## License

The Apache License 2.0 applies to the source code and documentation included in
the current repository, unless otherwise stated. See [`LICENSE`](LICENSE).

The license covers only what is in this repository. Research datasets, trained
models, and other materials kept elsewhere are not included. Get monitoring
data from the official information network and follow its terms.
