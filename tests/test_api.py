"""HTTP API behaviour, using the demo results committed in cache/ (no live API calls)."""
import pytest
from fastapi.testclient import TestClient

import cache
import jobs
import main
import models

client = TestClient(main.app)

SEEDED_VIDEO = "B4Xh4PzRtJM"  # a real result committed in cache/


def test_health():
    assert client.get("/health").json() == {"ok": True}


def test_bad_url_is_rejected():
    r = client.post("/analyze", json={"url": "https://example.com/not-youtube"})
    assert r.status_code == 400


def test_cached_video_returns_finished_job():
    r = client.post("/analyze", json={"url": f"https://www.youtube.com/shorts/{SEEDED_VIDEO}"})
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "done"

    job = client.get(f"/jobs/{body['job_id']}").json()
    assert job["video_id"] == SEEDED_VIDEO and job["status"] == "done"


def test_unknown_job_is_404():
    assert client.get("/jobs/doesnotexist").status_code == 404


def test_clearing_cache_needs_admin_key(monkeypatch):
    monkeypatch.setenv("ADMIN_KEY", "secret")
    assert client.delete("/cache").status_code == 403
    assert client.delete("/cache", headers={"X-Admin-Key": "wrong"}).status_code == 403


def test_cache_round_trip(tmp_path, monkeypatch):
    monkeypatch.setattr(cache, "CACHE_DIR", tmp_path)
    result = models.AnalysisResult(job_id="j", status="done", video_id="klhX42PAzsk",
                                   video_url="https://www.youtube.com/watch?v=klhX42PAzsk")
    assert cache.get("klhX42PAzsk") is None
    cache.set(result)
    assert cache.get("klhX42PAzsk").job_id == "j"
    assert cache.get("klhX42PAzsk", start_s=5) is None  # different clip range, different entry


def test_job_store_drops_oldest_past_cap(monkeypatch):
    monkeypatch.setattr(jobs, "MAX_JOBS", 3)
    monkeypatch.setattr(jobs, "_jobs", {})
    for i in range(5):
        jobs.create_job(f"j{i}", "klhX42PAzsk", "u")
    assert jobs.get_job("j0") is None and jobs.get_job("j1") is None
    assert jobs.get_job("j4") is not None
