"""Fact verification outcome mapping (no network)."""

import asyncio

from app.crawler.verifier import ArticleVerifier, ClaimCheck, VerificationResult


def test_all_supported_passes():
    outcome = ArticleVerifier.to_outcome(VerificationResult(claims=[ClaimCheck(claim="150 triệu euro", verdict="supported")]))
    assert outcome.status == "passed" and outcome.flags == []


def test_contradicted_claim_fails_with_report():
    result = VerificationResult(
        claims=[
            ClaimCheck(claim="khởi công tháng 6/2026", verdict="contradicted", note="source: June 2027"),
            ClaimCheck(claim="130 việc làm", verdict="supported"),
        ],
        names_private_person=True,
    )
    outcome = ArticleVerifier.to_outcome(result)
    assert outcome.status == "failed"
    assert outcome.flags == ["fact_check_failed", "private_person"]
    assert "June 2027" in outcome.report and "130" not in outcome.report


def test_without_client_returns_unavailable_flag():
    verifier = ArticleVerifier()
    verifier.client = None
    outcome = asyncio.run(verifier.verify(title="t", content="c", sources=[("u", "x")]))
    assert outcome.status in {"unavailable", "disabled"}
