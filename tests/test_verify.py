"""Verification rules: verdicts only from retrieved evidence, failures degrade to `unverified`."""
import asyncio
from types import SimpleNamespace

import pytest

import models
import verify


@pytest.mark.parametrize("rating, expected", [
    ("False", "refuted"),
    ("Pants on Fire", "refuted"),
    ("Untrue", "refuted"),
    ("Not true", "refuted"),
    ("Inaccurate", "refuted"),
    ("Incorrect", "refuted"),
    ("Mostly False", "disputed"),
    ("Half True", "disputed"),
    ("Misleading", "disputed"),
    ("Exaggerated", "disputed"),
    ("Unverified", "disputed"),
    ("True", "supported"),
    ("Correct", "supported"),
    ("Accurate", "supported"),
    ("Something nobody expected", "disputed"),
])
def test_rating_to_verdict(rating, expected):
    assert verify._rating_to_verdict(rating) == expected


def claim(cid="c1", checkable=True):
    return models.Claim(id=cid, text="Some claim", verbatim="", start_s=0, end_s=1,
                        claim_type="statistic", checkable=checkable)


def run(coro):
    return asyncio.run(coro)


def test_not_checkable_claim_is_skipped(monkeypatch):
    monkeypatch.setattr(verify, "factcheck_lookup", lambda _: pytest.fail("should not be called"))
    v = run(verify.verify_claim(claim(checkable=False), [0]))
    assert v.verdict == "not_checkable"


def test_a_failing_lookup_only_affects_its_own_claim(monkeypatch):
    def boom(_):
        raise RuntimeError("API down")
    monkeypatch.setattr(verify, "factcheck_lookup", boom)
    verdicts = run(verify.verify_claims([claim("c1"), claim("c2", checkable=False)]))
    assert [v.verdict for v in verdicts] == ["unverified", "not_checkable"]
    assert verdicts[0].evidence == [] and verdicts[0].evidence_source == "none"


def test_search_cap_forces_unverified(monkeypatch):
    monkeypatch.setattr(verify, "factcheck_lookup", lambda _: None)
    monkeypatch.setattr(verify, "grounding_lookup", lambda *_: pytest.fail("cap ignored"))
    v = run(verify.verify_claim(claim(), [verify.MAX_SEARCHES_PER_JOB]))
    assert v.verdict == "unverified"


# --- grounding_lookup with a fake Gemini response ---------------------------------------------

def fake_client(model_json: str, chunks=None):
    resp = SimpleNamespace(
        text=model_json,
        candidates=[SimpleNamespace(grounding_metadata=SimpleNamespace(grounding_chunks=chunks or []))],
    )
    return SimpleNamespace(models=SimpleNamespace(generate_content=lambda **_: resp))


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setenv("GEMINI_MODEL", "test-model")


def test_grounding_metadata_links_are_used(monkeypatch, env):
    chunk = SimpleNamespace(web=SimpleNamespace(uri="https://real.example/a", title="A"))
    monkeypatch.setattr(verify, "_get_client", lambda: fake_client(
        '{"verdict": "refuted", "confidence": 0.9, "reasoning": "r", "evidence": []}', [chunk]))
    v = verify.grounding_lookup("claim", "c1")
    assert v.verdict == "refuted"
    assert v.evidence_source == "grounding_metadata"
    assert v.evidence[0].url == "https://real.example/a"


def test_verdict_without_evidence_is_forced_unverified(monkeypatch, env):
    monkeypatch.setattr(verify, "_get_client", lambda: fake_client(
        '{"verdict": "refuted", "confidence": 0.9, "reasoning": "from memory", "evidence": []}'))
    v = verify.grounding_lookup("claim", "c1")
    assert v.verdict == "unverified"
    assert v.evidence_source == "none" and v.confidence == 0.0


def test_dead_fallback_links_are_dropped(monkeypatch, env):
    monkeypatch.setattr(verify, "_get_client", lambda: fake_client(
        '{"verdict": "refuted", "confidence": 0.9, "reasoning": "r", "evidence": ['
        '{"url": "https://live.example/x", "title": "Live"},'
        '{"url": "https://invented.example/y", "title": "Invented"}]}'))
    monkeypatch.setattr(verify, "_link_is_live", lambda url: "live" in url)
    v = verify.grounding_lookup("claim", "c1")
    assert [e.url for e in v.evidence] == ["https://live.example/x"]
    assert v.evidence_source == "schema_fallback"


def test_all_fallback_links_dead_means_unverified(monkeypatch, env):
    monkeypatch.setattr(verify, "_get_client", lambda: fake_client(
        '{"verdict": "refuted", "confidence": 0.9, "reasoning": "r", "evidence": ['
        '{"url": "https://invented.example/y", "title": "Invented"}]}'))
    monkeypatch.setattr(verify, "_link_is_live", lambda url: False)
    v = verify.grounding_lookup("claim", "c1")
    assert v.verdict == "unverified" and v.evidence == []


def test_non_http_links_are_never_live():
    assert verify._link_is_live("javascript:alert(1)") is False
    assert verify._link_is_live("") is False
