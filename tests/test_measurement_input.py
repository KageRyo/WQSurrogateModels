from __future__ import annotations

import httpx
import numpy as np
import pytest
from sklearn.linear_model import LinearRegression

from wqsurrogatemodels import api
from wqsurrogatemodels.enums import ModelTypeEnum
from wqsurrogatemodels.services import WaterQualityService

HEADER = "DO,BOD,NH3N,EC,SS\n"
SAMPLE = {"DO": 96.2, "BOD": 1.5, "NH3N": 0.22, "EC": 171, "SS": 2.6}
SAMPLE_SCORE = 89.542
CSV_ENDPOINTS = ["/api/v2/assessment/csv/summary", "/api/v2/assessment/csv/rows"]


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
async def client(monkeypatch: pytest.MonkeyPatch):
    service = WaterQualityService()
    service._models[ModelTypeEnum.LR] = LinearRegression().fit(np.eye(5), np.arange(5.0))
    monkeypatch.setattr(api, "service", service)
    transport = httpx.ASGITransport(app=api.app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as test_client:
        yield test_client


async def upload(client: httpx.AsyncClient, endpoint: str, text: str, model: str = "direct_wqi5") -> httpx.Response:
    return await client.post(
        endpoint, data={"model_type": model}, files={"file": ("input.csv", text.encode(), "text/csv")}
    )


@pytest.mark.anyio
@pytest.mark.parametrize("value", ["NaN", "Infinity", "-Infinity", '"nan"', "1e39"])
@pytest.mark.parametrize("model", ["direct_wqi5", "lr"])
async def test_single_assessment_rejects_values_that_cannot_be_scored(
    client: httpx.AsyncClient, value: str, model: str
) -> None:
    body = f'{{"DO":{value},"BOD":1.5,"NH3N":0.22,"EC":171,"SS":2.6,"model_type":"{model}"}}'
    response = await client.post(
        "/api/v2/assessment", content=body, headers={"Content-Type": "application/json"}
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_assessment_input"


@pytest.mark.anyio
@pytest.mark.parametrize("endpoint", CSV_ENDPOINTS)
@pytest.mark.parametrize("model", ["direct_wqi5", "lr"])
@pytest.mark.parametrize("row", ["96.2,,0.22,171,2.6", ",,,,", "96.2,1.5", "inf,1.5,0.22,171,2.6", "1e39,1.5,0.22,171,2.6"])
async def test_csv_rejects_rows_without_five_finite_measurements(
    client: httpx.AsyncClient, endpoint: str, model: str, row: str
) -> None:
    response = await upload(client, endpoint, f"{HEADER}96.2,1.5,0.22,171,2.6\n{row}\n", model)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_csv"


@pytest.mark.anyio
@pytest.mark.parametrize("model", ["direct_wqi5", "lr"])
async def test_csv_without_rows_has_no_summary(client: httpx.AsyncClient, model: str) -> None:
    summary = await upload(client, CSV_ENDPOINTS[0], HEADER, model)
    rows = await upload(client, CSV_ENDPOINTS[1], HEADER, model)

    assert summary.status_code == 400
    assert summary.json()["error"]["code"] == "invalid_csv"
    assert rows.status_code == 200
    assert rows.json()["scores"] == []


@pytest.mark.anyio
async def test_csv_values_stay_under_their_header_when_rows_end_with_a_comma(client: httpx.AsyncClient) -> None:
    response = await upload(client, CSV_ENDPOINTS[1], f"{HEADER}96.2,1.5,0.22,171,2.6,\n")

    assert response.json()["scores"] == [SAMPLE_SCORE]


@pytest.mark.anyio
@pytest.mark.parametrize("indicator", ["BOD", "EC"])
async def test_extreme_bod_and_ec_score_zero_for_that_indicator(client: httpx.AsyncClient, indicator: str) -> None:
    high = await client.post("/api/v2/assessment", json={**SAMPLE, indicator: 3000 if indicator == "BOD" else 80000})
    beyond_float_range = await client.post("/api/v2/assessment", json={**SAMPLE, indicator: 90000})

    assert beyond_float_range.status_code == 200
    assert beyond_float_range.json()["score"] == high.json()["score"]
    assert any(indicator in warning for warning in beyond_float_range.json()["warnings"])


@pytest.mark.anyio
async def test_nh3n_at_the_formula_pole_does_not_fail(client: httpx.AsyncClient) -> None:
    single = await client.post("/api/v2/assessment", json={**SAMPLE, "NH3N": -0.6236888})
    rows = await upload(client, CSV_ENDPOINTS[1], f"{HEADER}96.2,1.5,-0.6236888,171,2.6\n")

    assert single.status_code == rows.status_code == 200
    assert rows.json()["scores"] == [single.json()["score"]]
