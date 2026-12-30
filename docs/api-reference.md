# API Reference

This document summarizes the primary HTTP API exposed by `WQSurrogateModels`.

## Base Path

New clients should use `/api/v2/*`.

## Health and Discovery

### `GET /api/v2/health`

Checks service availability.

The response includes a `version` field sourced from the same canonical package
version used by the API metadata and distribution. It also reports the selected
`default_model`.

Example:

```bash
curl http://localhost:8001/api/v2/health
```

### `GET /api/v2/ready`

Checks whether the service is ready to accept assessments. Clients should use
this endpoint for readiness checks and reserve `/health` for process reachability.
It returns `200` with `status: "ready"` when configured required dependencies
are available, or `503` with `status: "not_ready"` when they are not. The
response reports whether the optional local dataset is available and a safe
availability summary for every supported model type; it never includes local
filesystem paths.

### `GET /api/v2/models`

Returns each supported `model_type` with its safe runtime metadata:
`available` and the model `version` when known. The direct WQI5 baseline is
always available. Local artifact paths, checksums, and other filesystem details
are never included in this client response.

### `GET /api/v2/categories`

Returns how many rows of the local dataset fall into each WQI5 category, for example `{"data": [{"category": "Excellent", "rating": 12}, ...]}`. `rating` is the row count.

### `GET /api/v2/percentile?score=82.5`

Returns the percentage of dataset scores at or below the supplied score, for example `{"percentile": 83.2}`.

Both endpoints read the `Score` column of the optional `DATASET_FILE`. They return `503` with `dataset_unavailable` when the file is missing, unreadable, or has no numeric `Score` column.

## Assessment

### `POST /api/v2/assessment`

Submits a single record for assessment.

Example request:

```json
{
  "DO": 70,
  "BOD": 2,
  "NH3N": 0.3,
  "EC": 400,
  "SS": 10,
  "model_type": "direct_wqi5"
}
```

Example `curl`:

```bash
curl -X POST http://localhost:8001/api/v2/assessment \
  -H "Content-Type: application/json" \
  -d '{"DO":70,"BOD":2,"NH3N":0.3,"EC":400,"SS":10,"model_type":"direct_wqi5"}'
```

Example response:

```json
{
  "score": 75.685,
  "category": "Good",
  "rating_range": "70 < WQI5 ≤ 85",
  "model_type": "direct_wqi5",
  "latency_ms": 0.123,
  "assessment": {
    "DO": "Fair",
    "BOD": "Good",
    "NH3N": "Fair",
    "EC": "Good",
    "SS": "Good"
  },
  "warnings": []
}
```

All five measurements are required and must be finite numbers. A missing value, `NaN`, `Infinity`, or a number larger than `3.4e38` returns `422` with `invalid_assessment_input`. `DO` is the saturation percentage, not mg/L. A value outside the recommended range is still scored and is listed in `warnings`.

### `POST /api/v2/assessment/csv/summary`

Accepts a CSV upload and returns a summary assessment.

Expected CSV header:

```text
DO,BOD,NH3N,EC,SS
```

Every row needs a finite number in all five columns. A blank or non-numeric cell returns `400` with `invalid_csv` for the whole file, and so does a summary request for a file without data rows. Other columns are ignored.

The optional multipart form field `model_type` uses one of the documented model
type values. If omitted, the configured backend default is used.

### `POST /api/v2/assessment/csv/rows`

Accepts a CSV upload and returns per-row results.

The response contains `scores` (one value per CSV row), `model_type`, and
`latency_ms`. A file with only the header returns an empty `scores` list.

## Error Responses

Application-level v2 failures use one stable response shape:

```json
{
  "error": {
    "code": "model_unavailable",
    "message": "The selected surrogate model is unavailable."
  }
}
```

The supported client-facing error codes are `invalid_assessment_input`,
`invalid_csv`, `model_unavailable`, `dataset_unavailable`,
`invalid_configuration`, and `internal_error`. HTTP request-schema validation
also uses this shape with status `422` and `invalid_assessment_input`; field
details remain available in server-side diagnostics rather than being exposed
to frontend users. The OpenAPI schema at `/openapi.json` lists the error statuses of each endpoint.

## Request IDs and Structured Logs

Every request receives an `X-Request-ID` response header. Include this value in
support reports so it can be matched with the backend's JSON stdout logs. The
header is exposed through CORS, so browser clients can read it too. The
request logs contain only bounded diagnostic fields: timestamp, request ID,
method, route, status, latency, selected model type where applicable, and an
error code for failures. Uploaded CSV contents and raw assessment measurements
are never logged.

## Model Types

Supported `model_type` values:

- `direct_wqi5`
- `lr`
- `mpr`
- `svm`
- `rf`
- `xgboost`
- `lightgbm`

## Legacy Endpoints

Legacy root-level endpoints remain available for backward compatibility:

- `GET /status`
- `GET /models`
- `GET /categories`
- `GET /percentile`
- `POST /predict`
- `POST /score/total/`
- `POST /score/all/`

New code should use `/api/v2/*`.
