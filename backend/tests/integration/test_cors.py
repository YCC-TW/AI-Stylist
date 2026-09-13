import pytest
from fastapi.testclient import TestClient


@pytest.mark.parametrize("origin", ["http://localhost:5173", "http://127.0.0.1:5173"])
@pytest.mark.parametrize("method", ["GET", "POST", "PATCH", "PUT", "DELETE"])
def test_local_frontend_preflight(client: TestClient, origin: str, method: str) -> None:
    response = client.options("/api/v1/clothing-items", headers={
        "Origin": origin,
        "Access-Control-Request-Method": method,
        "Access-Control-Request-Headers": "Content-Type",
    })
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin
    assert "access-control-allow-credentials" not in response.headers


def test_actual_response_allows_local_frontend(client: TestClient) -> None:
    response = client.get("/api/v1/clothing-items", headers={"Origin": "http://localhost:5173"})
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_other_origin_is_not_allowed(client: TestClient) -> None:
    headers = {"Origin": "https://example.com", "Access-Control-Request-Method": "PATCH"}
    assert client.options("/api/v1/clothing-items", headers=headers).status_code == 400
    response = client.get("/api/v1/clothing-items", headers=headers)
    assert "access-control-allow-origin" not in response.headers
