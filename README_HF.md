---
title: Fresher
emoji: 🚀
colorFrom: green
colorTo: gray
sdk: docker
app_port: 7860
pinned: false
short_description: Indian fresher, intern & early-career job radar
---

# Fresher — FresherRadar IN (v1)

Intelligent job scraper, ghost-job detector, resume auto-fill matcher, and application tracker for Indian freshers, graduates, and undergraduates.

## Required Space Secrets (Settings → Variables and secrets)

- `GROQ_API_KEY` — your **rotated** Groq API key (powers instant AI Search, Resume Auto-Fill & Career Coach)
- *(Optional)* `GROQ_MODEL` — defaults to `llama-3.3-70b-versatile`
- *(Optional)* `TELEGRAM_BOT_TOKEN` & `TELEGRAM_CHAT_ID` — for live alert digests
- *(Optional)* `OLLAMA_BASE_URL` — if running an external/local Ollama server

> Never commit or hardcode API keys in code or `README.md`.
