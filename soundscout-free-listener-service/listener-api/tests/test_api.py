import os
os.environ["SCRAPER_API_KEY"] = "test-secret"
from fastapi.testclient import TestClient
from src import api
client = TestClient(api.app)

def test_health(): assert client.get("/health").json()["status"] == "ok"
def test_requires_key(): assert client.post("/v1/artists/listeners", json={"artist_ids":["A"*22]}).status_code == 401
def test_rejects_invalid_id():
    r = client.post("/v1/artists/listeners", headers={"X-API-Key":"test-secret"}, json={"artist_ids":["bad"]})
    assert r.status_code == 422
def test_rejects_batch_over_limit():
    r = client.post("/v1/artists/listeners", headers={"X-API-Key":"test-secret"}, json={"artist_ids":["A"*22]*11})
    assert r.status_code == 422
