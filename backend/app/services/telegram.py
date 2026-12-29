"""Optional Telegram alert digest formatter & sender."""

from __future__ import annotations

import os
from typing import Any

import httpx


def format_digest_markdown(jobs: list[dict[str, Any]]) -> str:
    if not jobs:
        return "No matching new openings found for your alert criteria."
    lines = [f"🚀 *FresherRadar IN — {len(jobs)} Top Openings*\n"]
    for i, j in enumerate(jobs[:12], 1):
        role_badge = j.get("role_type", "role").replace("_", " ").title()
        locs = ", ".join((j.get("locations") or ["India"])[:2])
        meta = [role_badge, locs]
        if j.get("stipend_label"):
            meta.append(j["stipend_label"])
        if j.get("eligible_batches"):
            meta.append("Batch " + "/".join(str(b) for b in j["eligible_batches"][:2]))
        lines.append(
            f"{i}. *{j['company']}* — {j['title']}\n"
            f"   {' · '.join(meta)}\n"
            f"   [Apply Direct]({j['url']})\n"
        )
    return "\n".join(lines)


async def send_telegram_digest(
    jobs: list[dict[str, Any]],
    *,
    bot_token: str | None = None,
    chat_id: str | None = None,
) -> dict[str, Any]:
    token = bot_token or os.getenv("TELEGRAM_BOT_TOKEN")
    cid = chat_id or os.getenv("TELEGRAM_CHAT_ID")
    preview = format_digest_markdown(jobs)
    if not token or not cid:
        return {
            "sent": False,
            "mode": "preview_only",
            "message": "Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID to send live alerts.",
            "preview": preview,
        }
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={
                "chat_id": cid,
                "text": preview,
                "parse_mode": "Markdown",
                "disable_web_page_preview": True,
            },
        )
        if resp.status_code != 200:
            return {"sent": False, "mode": "error", "error": resp.text[:300], "preview": preview}
    return {"sent": True, "mode": "telegram", "preview": preview}
