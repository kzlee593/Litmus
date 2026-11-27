"""The concern score is plain arithmetic: refuted = 1, disputed = 0.5, over checkable claims."""
import json

import models
from score import compute_score


def claim(cid, checkable=True):
    return models.Claim(id=cid, text="t", verbatim="v", start_s=0, end_s=1,
                        claim_type="statistic", checkable=checkable)


def verdict(cid, v):
    return models.ClaimVerdict(claim_id=cid, verdict=v, confidence=1.0, reasoning="",
                               evidence_source="none")


def test_formula_weights_disputed_at_half():
    claims = [claim("c1"), claim("c2"), claim("c3"), claim("c4")]
    verdicts = [verdict("c1", "refuted"), verdict("c2", "refuted"),
                verdict("c3", "disputed"), verdict("c4", "supported")]
    s = compute_score(claims, verdicts)
    assert s.percentage == round((2 + 0.5) / 4 * 100)  # 62
    assert (s.refuted, s.disputed, s.supported, s.checkable_total) == (2, 1, 1, 4)
    assert s.limited_evidence is False


def test_no_checkable_claims_gives_no_percentage_not_zero():
    s = compute_score([claim("c1", checkable=False)], [verdict("c1", "not_checkable")])
    assert s.percentage is None
    assert s.not_checkable == 1


def test_mostly_unverified_flags_limited_evidence():
    claims = [claim("c1"), claim("c2"), claim("c3")]
    verdicts = [verdict("c1", "unverified"), verdict("c2", "unverified"), verdict("c3", "refuted")]
    assert compute_score(claims, verdicts).limited_evidence is True


def test_example_response_matches_formula():
    result = models.AnalysisResult(**json.load(open("example_response.json", encoding="utf-8")))
    s = compute_score(result.extraction.claims, result.verdicts)
    expected = round((s.refuted + 0.5 * s.disputed) / s.checkable_total * 100)
    assert s.percentage == expected
