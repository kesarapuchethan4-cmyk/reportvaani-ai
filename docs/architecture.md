# REPORTVAANI Architecture

REPORTVAANI follows a modular, security-first three-tier architecture:

1. **Frontend (`frontend/`)**: Next.js App Router + React + TypeScript + Tailwind CSS + Recharts.
   - Unified ChatGPT-style workspace (`/chat`, `/chat/[id]`) with voice controls (`useVoiceAssistant`), mid-conversation `+` attachment, SSE token/citation streaming, and slide-over `[Page X]` source viewer.
   - Document Library (`/documents`), Side-by-Side Viewer (`/documents/[id]`) with `LabResultsTable` & `LegalAnalysisPanel`, and Multi-Report Comparison (`/compare`).

2. **Backend (`backend/`)**: FastAPI + Pydantic v2 + PyMuPDF (`pymupdf`) + Tesseract OCR (`pytesseract` + Pillow) + `python-docx`.
   - Modular `LLMProvider` (`app/providers/llm.py`) for OpenAI / Gemini with deterministic local fallback.
   - Modular `SpeechProvider` (`app/voice/base.py`, `sarvam_provider.py`, `bhashini_provider.py`) with automatic client-side Web Speech API fallback.
   - RAG Engine (`app/ai/rag_engine.py`) supporting Document-Grounded RAG (`<untrusted_document>` isolation) and Open-Ended Symptom Guidance.
   - Medical Extractor & Comparator (`app/medical/extractor.py`, `comparator.py`) and Legal Analyzer (`app/legal/analyzer.py`).

3. **Database & Storage (`database/schema.sql`)**: Supabase PostgreSQL + `pgvector` HNSW index + private `user-documents` bucket + strict Row Level Security (`auth.uid() = user_id`).
