# Curiosidades Automatic

Automated Spanish-language curiosity video pipeline.

## Goal
Generate original Spanish curiosity videos using:
- Gemini API (free tier, subject to quota) for scripts
- Wikimedia Commons for reusable media, respecting each file's license and attribution
- Edge TTS for narration
- FFmpeg for video rendering
- YouTube Data API for uploads

## Important limitations
This repository is a starter implementation, not a promise of unlimited free hosting or guaranteed monetization. GitHub Actions, Gemini, Wikimedia, and YouTube each have limits and policies. YouTube upload requires OAuth credentials and a Google Cloud project. Never commit API keys, OAuth tokens, or client secrets.

## Setup
1. Add GitHub Actions secrets:
   - `GEMINI_API_KEY`
   - `YOUTUBE_CLIENT_SECRETS` (OAuth client JSON)
   - `YOUTUBE_TOKEN_JSON` (authorized token JSON)
2. Enable Actions and allow scheduled workflows.
3. Run **Generate video** manually once to test. After successful tests, enable the schedule in `.github/workflows/daily.yml`.

The workflow is designed to fail safely when credentials are missing. Review media licenses and generated facts before enabling unattended public uploads.
