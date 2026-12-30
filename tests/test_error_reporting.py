from __future__ import annotations

from pathlib import Path

import httpx
import pytest

from wqsurrogatemodels import api
from wqsurrogatemodels.artifacts import ArtifactValidationError, load_production_manifest
from wqsurrogatemodels.enums import ModelTypeEnum
from wqsurrogatemodels.schemas import ErrorResponseSchema
from wqsurrogatemodels.services import WaterQualityService
from wqsurrogatemodels.settings import Settings

ORIGIN = {"Origin": "https://water.example.com"}


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
async def client():
    # As in a real server, an exception that escapes the app becomes Starlette's response.
    transport = httpx.ASGITransport(app=api.app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as test_client:
        yield test_client


@pytest.mark.anyio
async def test_browser_client_can_read_an_unexpected_error_and_its_request_id(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def fail(_: float) -> float:
        raise KeyError("unexpected")

    monkeypatch.setattr(api.service, "calculate_percentile", fail)
    response = await client.get("/api/v2/percentile?score=50", headers=ORIGIN)

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert response.headers["X-Request-ID"]
    assert "access-control-allow-origin" in response.headers
    assert "x-request-id" in response.headers["access-control-expose-headers"].lower()
    assert "KeyError" in caplog.text


@pytest.mark.anyio
@pytest.mark.parametrize("content", [b"", b"\xff\xfe\x00\x81", b"DO,BOD\n1,2\n", b"Score\nhigh\n"])
async def test_unusable_optional_dataset_reports_unavailable_on_every_request(
    client: httpx.AsyncClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, content: bytes
) -> None:
    dataset = tmp_path / "dataset.csv"
    dataset.write_bytes(content)
    monkeypatch.setattr(api, "service", WaterQualityService(Settings(project_root=tmp_path, dataset_path=dataset)))

    assert (await client.get("/api/v2/ready")).status_code == 200
    for path in ["percentile?score=50", "percentile?score=50", "categories", "categories"]:
        response = await client.get(f"/api/v2/{path}")
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "dataset_unavailable"


@pytest.mark.anyio
@pytest.mark.parametrize("score", ["nan", "inf"])
async def test_percentile_needs_a_finite_score(client: httpx.AsyncClient, score: str) -> None:
    assert (await client.get(f"/api/v2/percentile?score={score}")).status_code == 422


@pytest.mark.anyio
async def test_unreadable_artifact_makes_only_that_model_unavailable(
    client: httpx.AsyncClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    manifest = Path(__file__).parents[1] / "models" / "production_model_manifest.json"
    service = WaterQualityService(Settings(project_root=tmp_path, production_manifest_path=manifest))
    artifact = tmp_path / service.production_manifest.artifact_for(ModelTypeEnum.LR).relative_path
    artifact.parent.mkdir(parents=True)
    artifact.touch()

    def deny(path: Path) -> str:
        raise PermissionError(13, "Permission denied", str(path))

    monkeypatch.setattr("wqsurrogatemodels.artifacts.sha256_file", deny)
    monkeypatch.setattr(api, "service", service)
    models = await client.get("/api/v2/models")
    assessment = await client.post(
        "/api/v2/assessment",
        json={"DO": 96.2, "BOD": 1.5, "NH3N": 0.22, "EC": 171, "SS": 2.6, "model_type": "lr"},
    )

    assert models.status_code == 200
    assert {"model_type": "lr", "available": False, "version": None} in models.json()["models"]
    assert assessment.status_code == 503
    assert assessment.json()["error"]["code"] == "model_unavailable"


def test_unreadable_manifest_is_a_configuration_error(tmp_path: Path) -> None:
    with pytest.raises(ArtifactValidationError, match="cannot be read"):
        load_production_manifest(tmp_path)


def test_openapi_describes_the_error_body_the_api_returns() -> None:
    schema = api.app.openapi()
    error_schema = {"$ref": f"#/components/schemas/{ErrorResponseSchema.__name__}"}
    documented = {
        (path, status): response["content"]["application/json"]["schema"]
        for path, operations in schema["paths"].items()
        for operation in operations.values()
        for status, response in operation["responses"].items()
        if status != "200" and not path.endswith("/ready")
    }

    assert ("/api/v2/assessment", "422") in documented
    assert ("/api/v2/assessment/csv/summary", "400") in documented
    assert all(value == error_schema for value in documented.values())
