# REPORTVAANI — *"DON'T JUST READ IT. UNDERSTAND IT."*

A ChatGPT-style, voice-first, multilingual AI document and health assistant built for Indian patients, senior citizens, visually impaired users, families, and legal document readers.

## Key Capabilities
- **Unified ChatGPT-Style Workspace (`/chat` & `/chat/[id]`):**
  - **Open-Ended Health & Symptom Guidance:** Ask anything by voice or text (e.g., fever triage in Telugu or English) with safe home-care guidance, clarifying questions, clickable quick-reply chips, red-flag warnings, and an inline *"Upload Lab Report"* CTA.
  - **Document-Grounded RAG:** Attach PDFs, images, DOCX, or TXT files mid-conversation (`+` button) for page-by-page answers with clickable `[Page X]` citations.
- **8 Indian Languages:** Telugu (`te`), Hindi (`hi`), English (`en`), Tamil (`ta`), Kannada (`kn`), Malayalam (`ml`), Marathi (`mr`), and Bengali (`bn`) with code-mixing support.
- **Hybrid Document Processing:** PyMuPDF (`pymupdf`) text & Markdown table extraction + `250 DPI` Tesseract OCR fallback (`pytesseract` + Pillow) + `DOCX`/`TXT` support, 20 MB limit, encrypted PDF rejection, and `[UNREADABLE OR BLANK PAGE]` honesty.
- **Voice-First Engine:** Modular `SpeechProvider` for **Sarvam AI** (`Saaras` / `Bulbul v4 Flash`) and **BHASHINI ULCA** (`getModelsPipeline` + Dhruva inference) with automatic client-side **Web Speech API** fallback (`0.75x–1.25x` playback speed, Pause/Resume/Stop/Repeat, and instant interruption).
- **Medical Report Comparison (`/compare`):** Structured extraction of CBC, Blood Sugar, Lipid, Thyroid, LFT, KFT, and Urine panels with strict unit-compatibility validation (`mg/dL` vs `mmol/L`) and Recharts trend charts with shaded reference-range bands.
- **Legal Document Analyzer:** Extracts document type, parties, dates/deadlines, obligations, plain-language clause explanations with `[Page X]` citations, legal glossary, and mandatory multilingual advocate disclaimer.

## Documentation
- [Architecture Overview](docs/architecture.md)
- [API Reference](docs/api.md)
- [Privacy, Security & Safety](docs/privacy.md)

## Quick Start with Docker
Run the entire ReportVaani stack (`backend` on `:8000` + `frontend` on `:3000`) with one command:

```bash
cp .env.example .env
cp backend/.env.example backend/.env
cp frontend/.env.local.example frontend/.env.local
docker compose up --build
```

- **Frontend:** `http://localhost:3000` (built with `NEXT_PUBLIC_API_URL=http://localhost:8000`)
- **Backend API & Docs:** `http://localhost:8000/health` and `http://localhost:8000/docs`
- Uploaded documents and SQLite data persist across restarts in the `reportvaani_data` Docker volume.

## Setup & Local Execution
1. **Environment Files:**
   - Copy `backend/.env.example` to `backend/.env` and fill in `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`, and optional `OPENAI_API_KEY` / `GEMINI_API_KEY` / `SARVAM_API_KEY` / `BHASHINI_*`.
   - Copy `frontend/.env.local.example` to `frontend/.env.local` and fill in `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`, and `NEXT_PUBLIC_API_BASE_URL`.
2. **Database Migration:**
   - Run `database/schema.sql` in your Supabase SQL Editor to create all tables, `pgvector` HNSW index, `match_document_chunks` RPC, RLS policies, and the private `user-documents` storage bucket.
3. **Install & Run Backend:**
   ```bash
   python -m venv backend/.venv
   backend\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
   backend\.venv\Scripts\uvicorn.exe app.main:app --app-dir backend --reload --port 8000
   ```
4. **Install & Run Frontend:**
   ```bash
   npm --prefix frontend install
   npm --prefix frontend run dev
   ```

## Automated Verification
```bash
backend\.venv\Scripts\python.exe -m pytest backend/tests -v
npm --prefix frontend run build
```

## AI Provider Configuration (Gemini & OpenAI)
ReportVaani supports both **Google Gemini** and **OpenAI** through a unified `LLMProvider` interface in `backend/app/providers/llm.py`. You can switch providers anytime in `backend/.env` without modifying Python code.

### 1. Required Environment Variables (`backend/.env`)
Copy `backend/.env.example` to `backend/.env` and configure:
```env
# AI Provider: gemini or openai
LLM_PROVIDER=gemini

# Google Gemini
GEMINI_API_KEY=your-gemini-api-key
GEMINI_MODEL=gemini-2.5-flash

# OpenAI
OPENAI_API_KEY=your-openai-api-key
OPENAI_MODEL=gpt-4o-mini
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
```

### 2. Switching Providers
- **Use Google Gemini:** Set `LLM_PROVIDER=gemini` and provide `GEMINI_API_KEY`. Uses Gemini for chat, SSE streaming, multimodal vision OCR fallback, and `text-embedding-004` embeddings (normalized to 1536 dimensions).
- **Use OpenAI:** Set `LLM_PROVIDER=openai` and provide `OPENAI_API_KEY`. Uses OpenAI Chat Completions, Vision OCR fallback, and `OPENAI_EMBEDDING_MODEL` (`text-embedding-3-small`, 1536 dimensions).
- **Security:** Keep all API keys strictly in `backend/.env` (or cloud secret settings). Never place API keys in `frontend/.env.local` or `NEXT_PUBLIC_*` variables.

## Production Deployment Notes
- Deploy `frontend/` to Vercel or Node.js hosting with `NEXT_PUBLIC_*` variables only.
- Deploy `backend/` to Fly.io / Render / Cloud Run with `backend/.env` secrets (never expose LLM, Speech, or Service Role keys to the client).
