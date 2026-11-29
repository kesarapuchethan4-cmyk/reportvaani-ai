# Privacy, Security & Safety Architecture

- **Zero Client Secrets**: All LLM, Speech, and Supabase Service Role keys reside strictly in backend `.env`.
- **Row Level Security**: Every user-owned table enforces `auth.uid() = user_id` and private Storage bucket `user-documents` restricts object access to `{user_id}/*`.
- **Prompt-Injection Defense**: Extracted document text is wrapped inside `<untrusted_document>` delimiters and treated strictly as data.
- **Medical Guardrails**: No disease diagnosis, no medication/dosage prescribing, reference-range context required, and unit-mismatch blocking (`mg/dL` vs `mmol/L`) in report comparisons.
- **Legal Guardrails**: Mandatory multilingual disclaimer noting that AI explanations do not replace a qualified advocate.
