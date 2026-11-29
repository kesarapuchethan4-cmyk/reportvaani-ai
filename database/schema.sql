-- ============================================================================
-- REPORTVAANI Database Schema (Supabase PostgreSQL + pgvector)
-- Enforces strict Row Level Security (auth.uid() = user_id) on all tables.
-- ============================================================================

-- Extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "vector";

-- ----------------------------------------------------------------------------
-- 1. PROFILES
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.profiles (
    id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    user_id UUID NOT NULL UNIQUE REFERENCES auth.users(id) ON DELETE CASCADE,
    full_name TEXT DEFAULT '',
    preferred_language TEXT NOT NULL DEFAULT 'en' CHECK (preferred_language IN ('te','hi','en','ta','kn','ml','mr','bn')),
    explanation_style TEXT NOT NULL DEFAULT 'simple' CHECK (explanation_style IN ('simple','beginner','detailed','technical')),
    auto_speak BOOLEAN NOT NULL DEFAULT FALSE,
    speech_rate NUMERIC(3,2) NOT NULL DEFAULT 1.00 CHECK (speech_rate >= 0.75 AND speech_rate <= 1.25),
    onboarding_completed BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;

CREATE POLICY "profiles_select_own" ON public.profiles
    FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY "profiles_insert_own" ON public.profiles
    FOR INSERT WITH CHECK (auth.uid() = user_id);
CREATE POLICY "profiles_update_own" ON public.profiles
    FOR UPDATE USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
CREATE POLICY "profiles_delete_own" ON public.profiles
    FOR DELETE USING (auth.uid() = user_id);

-- ----------------------------------------------------------------------------
-- 2. DOCUMENTS
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.documents (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    title TEXT NOT NULL DEFAULT '',
    filename TEXT NOT NULL,
    file_type TEXT NOT NULL,
    file_size BIGINT NOT NULL CHECK (file_size > 0 AND file_size <= 20971520),
    storage_path TEXT NOT NULL,
    document_type TEXT NOT NULL DEFAULT 'general' CHECK (document_type IN ('medical','legal','general','unknown')),
    document_category TEXT NOT NULL DEFAULT 'general',
    page_count INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','processing','completed','ready','failed')),
    error_message TEXT,
    report_date DATE,
    summary TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_documents_user_created ON public.documents(user_id, created_at DESC);

ALTER TABLE public.documents ENABLE ROW LEVEL SECURITY;

CREATE POLICY "documents_select_own" ON public.documents
    FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY "documents_insert_own" ON public.documents
    FOR INSERT WITH CHECK (auth.uid() = user_id);
CREATE POLICY "documents_update_own" ON public.documents
    FOR UPDATE USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
CREATE POLICY "documents_delete_own" ON public.documents
    FOR DELETE USING (auth.uid() = user_id);

-- ----------------------------------------------------------------------------
-- 3. DOCUMENT PAGES (Page-by-page extracted text & OCR metadata)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.document_pages (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    document_id UUID NOT NULL REFERENCES public.documents(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    page_number INTEGER NOT NULL CHECK (page_number >= 1),
    extracted_text TEXT NOT NULL DEFAULT '',
    ocr_used BOOLEAN NOT NULL DEFAULT FALSE,
    extraction_method TEXT NOT NULL DEFAULT 'pymupdf',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (document_id, page_number)
);

CREATE INDEX IF NOT EXISTS idx_document_pages_doc ON public.document_pages(document_id, page_number);

ALTER TABLE public.document_pages ENABLE ROW LEVEL SECURITY;

CREATE POLICY "document_pages_select_own" ON public.document_pages
    FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY "document_pages_insert_own" ON public.document_pages
    FOR INSERT WITH CHECK (auth.uid() = user_id);
CREATE POLICY "document_pages_update_own" ON public.document_pages
    FOR UPDATE USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
CREATE POLICY "document_pages_delete_own" ON public.document_pages
    FOR DELETE USING (auth.uid() = user_id);

-- ----------------------------------------------------------------------------
-- 4. DOCUMENT CHUNKS (pgvector HNSW index for RAG)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.document_chunks (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    document_id UUID NOT NULL REFERENCES public.documents(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    page_number INTEGER NOT NULL CHECK (page_number >= 1),
    chunk_index INTEGER NOT NULL CHECK (chunk_index >= 0),
    section_heading TEXT DEFAULT '',
    content TEXT NOT NULL,
    embedding vector(1536),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_document_chunks_doc ON public.document_chunks(document_id, page_number, chunk_index);
CREATE INDEX IF NOT EXISTS idx_document_chunks_embedding_hnsw
    ON public.document_chunks USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);

ALTER TABLE public.document_chunks ENABLE ROW LEVEL SECURITY;

CREATE POLICY "document_chunks_select_own" ON public.document_chunks
    FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY "document_chunks_insert_own" ON public.document_chunks
    FOR INSERT WITH CHECK (auth.uid() = user_id);
CREATE POLICY "document_chunks_update_own" ON public.document_chunks
    FOR UPDATE USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
CREATE POLICY "document_chunks_delete_own" ON public.document_chunks
    FOR DELETE USING (auth.uid() = user_id);

-- ----------------------------------------------------------------------------
-- 5. CONVERSATIONS & MESSAGES
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.conversations (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    title TEXT NOT NULL DEFAULT 'New Conversation',
    language TEXT NOT NULL DEFAULT 'en' CHECK (language IN ('te','hi','en','ta','kn','ml','mr','bn')),
    explanation_style TEXT NOT NULL DEFAULT 'simple' CHECK (explanation_style IN ('simple','beginner','detailed','technical')),
    attached_document_ids UUID[] NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_conversations_user_updated ON public.conversations(user_id, updated_at DESC);

ALTER TABLE public.conversations ENABLE ROW LEVEL SECURITY;

CREATE POLICY "conversations_select_own" ON public.conversations
    FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY "conversations_insert_own" ON public.conversations
    FOR INSERT WITH CHECK (auth.uid() = user_id);
CREATE POLICY "conversations_update_own" ON public.conversations
    FOR UPDATE USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
CREATE POLICY "conversations_delete_own" ON public.conversations
    FOR DELETE USING (auth.uid() = user_id);

CREATE TABLE IF NOT EXISTS public.messages (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    conversation_id UUID NOT NULL REFERENCES public.conversations(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK (role IN ('user','assistant','system')),
    content TEXT NOT NULL,
    citations JSONB NOT NULL DEFAULT '[]'::jsonb,
    follow_up_chips JSONB NOT NULL DEFAULT '[]'::jsonb,
    document_ids UUID[] NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_messages_conv_created ON public.messages(conversation_id, created_at ASC);

ALTER TABLE public.messages ENABLE ROW LEVEL SECURITY;

CREATE POLICY "messages_select_own" ON public.messages
    FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY "messages_insert_own" ON public.messages
    FOR INSERT WITH CHECK (auth.uid() = user_id);
CREATE POLICY "messages_update_own" ON public.messages
    FOR UPDATE USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
CREATE POLICY "messages_delete_own" ON public.messages
    FOR DELETE USING (auth.uid() = user_id);

-- ----------------------------------------------------------------------------
-- 6. EXTRACTED MEDICAL VALUES (Structured lab panels & report comparison)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.extracted_medical_values (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    document_id UUID NOT NULL REFERENCES public.documents(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    panel_name TEXT NOT NULL DEFAULT 'General',
    test_name TEXT NOT NULL,
    canonical_test_name TEXT NOT NULL,
    value_numeric DOUBLE PRECISION,
    value_text TEXT NOT NULL,
    unit TEXT DEFAULT '',
    reference_range TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'unknown' CHECK (status IN ('low','normal','high','unknown')),
    page_number INTEGER NOT NULL DEFAULT 1,
    report_date DATE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_medical_values_user_test ON public.extracted_medical_values(user_id, canonical_test_name, report_date);

ALTER TABLE public.extracted_medical_values ENABLE ROW LEVEL SECURITY;

CREATE POLICY "medical_values_select_own" ON public.extracted_medical_values
    FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY "medical_values_insert_own" ON public.extracted_medical_values
    FOR INSERT WITH CHECK (auth.uid() = user_id);
CREATE POLICY "medical_values_update_own" ON public.extracted_medical_values
    FOR UPDATE USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
CREATE POLICY "medical_values_delete_own" ON public.extracted_medical_values
    FOR DELETE USING (auth.uid() = user_id);

-- ----------------------------------------------------------------------------
-- 7. LEGAL ANALYSES
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.legal_analyses (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    document_id UUID NOT NULL UNIQUE REFERENCES public.documents(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    parties JSONB NOT NULL DEFAULT '[]'::jsonb,
    dates_deadlines JSONB NOT NULL DEFAULT '[]'::jsonb,
    obligations JSONB NOT NULL DEFAULT '[]'::jsonb,
    clauses JSONB NOT NULL DEFAULT '[]'::jsonb,
    disclaimer TEXT NOT NULL DEFAULT 'AI explanation does not replace advice from a qualified advocate.',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE public.legal_analyses ENABLE ROW LEVEL SECURITY;

CREATE POLICY "legal_analyses_select_own" ON public.legal_analyses
    FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY "legal_analyses_insert_own" ON public.legal_analyses
    FOR INSERT WITH CHECK (auth.uid() = user_id);
CREATE POLICY "legal_analyses_update_own" ON public.legal_analyses
    FOR UPDATE USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
CREATE POLICY "legal_analyses_delete_own" ON public.legal_analyses
    FOR DELETE USING (auth.uid() = user_id);

-- ----------------------------------------------------------------------------
-- 7B. DOCUMENT COMPARISONS (Saved multi-report comparison snapshots)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.document_comparisons (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    document_ids UUID[] NOT NULL,
    language_code TEXT NOT NULL DEFAULT 'en',
    explanation_style TEXT NOT NULL DEFAULT 'simple',
    comparisons JSONB NOT NULL DEFAULT '[]'::jsonb,
    warnings JSONB NOT NULL DEFAULT '[]'::jsonb,
    summary TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE public.document_comparisons ENABLE ROW LEVEL SECURITY;

CREATE POLICY "document_comparisons_select_own" ON public.document_comparisons
    FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY "document_comparisons_insert_own" ON public.document_comparisons
    FOR INSERT WITH CHECK (auth.uid() = user_id);
CREATE POLICY "document_comparisons_delete_own" ON public.document_comparisons
    FOR DELETE USING (auth.uid() = user_id);

-- ----------------------------------------------------------------------------
-- 8. VECTOR SIMILARITY RPC: match_document_chunks
-- ----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.match_document_chunks(
    query_embedding vector(1536),
    match_count INT DEFAULT 6,
    filter_document_ids UUID[] DEFAULT NULL,
    match_threshold FLOAT DEFAULT 0.25
)
RETURNS TABLE (
    id UUID,
    document_id UUID,
    page_number INTEGER,
    chunk_index INTEGER,
    content TEXT,
    similarity FLOAT
)
LANGUAGE sql
STABLE
SECURITY INVOKER
AS $$
    SELECT
        dc.id,
        dc.document_id,
        dc.page_number,
        dc.chunk_index,
        dc.content,
        1 - (dc.embedding <=> query_embedding) AS similarity
    FROM public.document_chunks dc
    WHERE dc.user_id = auth.uid()
      AND dc.embedding IS NOT NULL
      AND (filter_document_ids IS NULL OR dc.document_id = ANY(filter_document_ids))
      AND (1 - (dc.embedding <=> query_embedding)) >= match_threshold
    ORDER BY dc.embedding <=> query_embedding
    LIMIT match_count;
$$;

-- ----------------------------------------------------------------------------
-- 9. PRIVATE SUPABASE STORAGE BUCKET: user-documents
-- ----------------------------------------------------------------------------
INSERT INTO storage.buckets (id, name, public)
VALUES ('user-documents', 'user-documents', false)
ON CONFLICT (id) DO NOTHING;

CREATE POLICY "storage_user_documents_select" ON storage.objects
    FOR SELECT USING (
        bucket_id = 'user-documents'
        AND auth.uid()::text = (storage.foldername(name))[1]
    );

CREATE POLICY "storage_user_documents_insert" ON storage.objects
    FOR INSERT WITH CHECK (
        bucket_id = 'user-documents'
        AND auth.uid()::text = (storage.foldername(name))[1]
    );

CREATE POLICY "storage_user_documents_delete" ON storage.objects
    FOR DELETE USING (
        bucket_id = 'user-documents'
        AND auth.uid()::text = (storage.foldername(name))[1]
    );

-- ----------------------------------------------------------------------------
-- 10. SCHEMA & TABLE PRIVILEGES (Required for authenticated & service_role)
-- ----------------------------------------------------------------------------
GRANT USAGE ON SCHEMA public TO anon, authenticated, service_role;
GRANT ALL ON ALL TABLES IN SCHEMA public TO authenticated, service_role;
GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO authenticated, service_role;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO authenticated, service_role;
