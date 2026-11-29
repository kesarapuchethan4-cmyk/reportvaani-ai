# REPORTVAANI API Reference

All endpoints under `/api/v1/*` (except `/health`, `/api/v1/languages`, and `/api/v1/voice/status`) require `Authorization: Bearer <supabase_jwt>`.

## System & Auth
- `GET /health` — Service health and provider configuration status.
- `GET /api/v1/languages` — Supported 8 Indian languages and explanation styles.
- `GET /api/v1/auth/me` — Verified Supabase user profile claims.

## Documents
- `POST /api/v1/documents/upload` — Upload PDF/JPG/JPEG/PNG/DOCX/TXT (<= 20 MB), extract pages, chunk, and index.
- `GET /api/v1/documents` — List authenticated user's documents.
- `GET /api/v1/documents/{document_id}` — Document metadata, signed Storage URL, and page-by-page text.
- `DELETE /api/v1/documents/{document_id}` — Delete storage object and cascade-delete DB records.

## Chat & Conversations
- `GET /api/v1/conversations`, `POST /api/v1/conversations`, `PATCH /api/v1/conversations/{id}`, `DELETE /api/v1/conversations/{id}`
- `GET /api/v1/conversations/{id}/messages`
- `POST /api/v1/chat/stream` — SSE stream emitting `meta`, `token`, `cited_pages`, `suggested_actions`, `show_upload_cta`, `done`.

## Voice
- `GET /api/v1/voice/status` — Active speech provider (`sarvam`, `bhashini`, or `web_speech_fallback`).
- `POST /api/v1/voice/stt` — Speech-to-text transcription.
- `POST /api/v1/voice/tts` — Markdown-cleaned text-to-speech synthesis.

## Medical & Legal
- `GET /api/v1/medical/documents/{document_id}/values` & `POST /api/v1/medical/extract/{document_id}`
- `POST /api/v1/medical/compare` — Unit-checked chronological comparison across 2+ reports.
- `POST /api/v1/legal/documents/{document_id}/analyze` — Structured legal parties, deadlines, clauses, glossary, and disclaimer.
