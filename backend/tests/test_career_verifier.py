"""Unit tests for the automated Career Page Verification Agent."""

from __future__ import annotations

import asyncio

import httpx

from app.fetchers.generic_career import is_safe_public_url, verify_career_page
from scripts.verify_submit_source import _parse_issue_fields


def test_blocks_private_and_social_urls():
    assert not is_safe_public_url("http://127.0.0.1:8000/careers")[0]
    assert not is_safe_public_url("http://localhost/jobs")[0]
    assert not is_safe_public_url("ftp://example.com/careers")[0]
    assert not is_safe_public_url("https://www.youtube.com/watch?v=abc")[0]
    assert not is_safe_public_url("https://instagram.com/company")[0]
    assert is_safe_public_url("https://boards.greenhouse.io/razorpay")[0]


def test_parse_issue_fields_extracts_metadata():
    fields = _parse_issue_fields(
        "[Career Page] Razorpay",
        "Company: Razorpay\nURL: https://boards.greenhouse.io/razorpay\nDomain: IT\nSector: Fintech\n",
    )
    assert fields["name"] == "Razorpay"
    assert fields["url"] == "https://boards.greenhouse.io/razorpay"
    assert fields["domain"] == "IT"
    assert fields["tag"] == "Fintech"


def test_verify_rejects_non_career_html():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "text/html"},
            text="<html><head><title>Delicious Pasta Recipes</title></head><body><p>Boil water and add salt.</p></body></html>",
        )

    async def _run():
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            return await verify_career_page(client, name="PastaBlog", url="https://pastablog.example/recipes")

    res = asyncio.run(_run())
    assert res["is_career_page"] is False


def test_verify_accepts_jsonld_job_posting():
    html = """
    <html>
      <head>
        <title>Careers at Acme</title>
        <script type="application/ld+json">
        {"@context":"https://schema.org","@type":"JobPosting","title":"Software Engineer Intern","description":"Join us in Bengaluru","url":"https://acme.example/jobs/1"}
        </script>
      </head>
      <body><h1>Open Roles</h1></body>
    </html>
    """

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"content-type": "text/html"}, text=html)

    async def _run():
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            return await verify_career_page(client, name="Acme", url="https://acme.example/careers")

    res = asyncio.run(_run())
    assert res["is_career_page"] is True
    assert res["detected_ats"] == "jsonld"
    assert res["job_count"] == 1
