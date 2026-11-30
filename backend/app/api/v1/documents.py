from datetime import datetime, timezone
import os
import uuid
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse, Response

from app.core.auth import AuthenticatedUser, verify_local_jwt
from app.core.config import get_settings
from app.core.database import ensure_user_exists, get_db, get_uploads_dir
from app.core.firebase import (
    delete_blob,
    download_blob,
    is_firebase_storage_enabled,
    upload_blob,
)
from app.document_processing.extractor import (
    DocumentValidationError,
    EncryptedDocumentError,
    extract_document_pages,
    validate_upload_file,
)
from app.document_processing.indexer import index_document

router = APIRouter(prefix="/api/v1/documents", tags=["documents"])


@router.post("/upload")
async def upload_document(
    file: UploadFile = File(...),
    user: AuthenticatedUser = Depends(verify_local_jwt),
):
    settings = get_settings()
    data = await file.read()
    filename = os.path.basename(file.filename or "document")

    try:
        ext = validate_upload_file(
            filename=filename,
            content_type=file.content_type,
            data=data,
            max_bytes=settings.max_upload_bytes,
        )
    except DocumentValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    document_id = str(uuid.uuid4())
    rel_path = f"{user.user_id}/{document_id}/{filename}"
    if is_firebase_storage_enabled():
        upload_blob(rel_path, data, content_type=file.content_type or "application/octet-stream")
    else:
        abs_dir = os.path.join(get_uploads_dir(), user.user_id, document_id)
        os.makedirs(abs_dir, exist_ok=True)
        abs_path = os.path.join(abs_dir, filename)
        with open(abs_path, "wb") as fh:
            fh.write(data)

    now_iso = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        ensure_user_exists(conn, user.user_id)
        conn.execute(
            """
            INSERT INTO documents (
                id, user_id, title, filename, file_type, file_size, storage_path, status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'processing', ?, ?)
            """,
            (document_id, user.user_id, filename, filename, ext.lstrip("."), len(data), rel_path, now_iso, now_iso),
        )

    try:
        _, pages = extract_document_pages(filename, data)
        result = await index_document(
            document_id=document_id,
            user_id=user.user_id,
            filename=filename,
            file_type=ext.lstrip("."),
            file_size=len(data),
            storage_path=rel_path,
            pages=pages,
        )
        return {
            "id": document_id,
            "title": filename,
            "file_type": ext.lstrip("."),
            "document_category": result["document_category"],
            "page_count": result["page_count"],
            "chunk_count": result["chunk_count"],
            "status": "completed",
            "created_at": now_iso,
        }
    except (EncryptedDocumentError, DocumentValidationError) as exc:
        with get_db() as conn:
            conn.execute(
                "UPDATE documents SET status = 'failed', error_message = ? WHERE id = ? AND user_id = ?",
                (str(exc), document_id, user.user_id),
            )
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except Exception as exc:
        with get_db() as conn:
            conn.execute(
                "UPDATE documents SET status = 'failed', error_message = ? WHERE id = ? AND user_id = ?",
                (str(exc), document_id, user.user_id),
            )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Document processing failed: {exc}",
        )


@router.get("")
async def list_documents(user: AuthenticatedUser = Depends(verify_local_jwt)):
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT id, title, filename, file_type, document_category, page_count, status, created_at
            FROM documents
            WHERE user_id = ?
            ORDER BY created_at DESC
            """,
            (user.user_id,),
        ).fetchall()
    return {"documents": [dict(r) for r in rows]}


@router.get("/{document_id}")
async def get_document(
    document_id: str,
    user: AuthenticatedUser = Depends(verify_local_jwt),
):
    with get_db() as conn:
        doc = conn.execute(
            "SELECT * FROM documents WHERE id = ? AND user_id = ?",
            (document_id, user.user_id),
        ).fetchone()
        if not doc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

        pages = conn.execute(
            """
            SELECT page_number, extracted_text, ocr_used, extraction_method
            FROM document_pages
            WHERE document_id = ? AND user_id = ?
            ORDER BY page_number ASC
            """,
            (document_id, user.user_id),
        ).fetchall()

    return {
        "document": dict(doc),
        "signed_url": f"/api/v1/documents/{document_id}/file",
        "pages": [
            {
                "page_number": p["page_number"],
                "extracted_text": p["extracted_text"],
                "ocr_used": bool(p["ocr_used"]),
                "extraction_method": p["extraction_method"],
            }
            for p in pages
        ],
    }


@router.get("/{document_id}/file")
async def download_document_file(
    document_id: str,
    user: AuthenticatedUser = Depends(verify_local_jwt),
):
    with get_db() as conn:
        doc = conn.execute(
            "SELECT filename, storage_path FROM documents WHERE id = ? AND user_id = ?",
            (document_id, user.user_id),
        ).fetchone()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    if is_firebase_storage_enabled():
        try:
            content = download_blob(doc["storage_path"])
        except Exception:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stored file not found.")
        return Response(
            content=content,
            media_type="application/octet-stream",
            headers={"Content-Disposition": f'attachment; filename="{doc["filename"]}"'},
        )

    abs_path = os.path.join(get_uploads_dir(), doc["storage_path"])
    if not os.path.exists(abs_path):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stored file not found.")
    return FileResponse(abs_path, filename=doc["filename"])


@router.delete("/{document_id}")
async def delete_document(
    document_id: str,
    user: AuthenticatedUser = Depends(verify_local_jwt),
):
    with get_db() as conn:
        doc = conn.execute(
            "SELECT id, storage_path FROM documents WHERE id = ? AND user_id = ?",
            (document_id, user.user_id),
        ).fetchone()
        if not doc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

        if is_firebase_storage_enabled():
            delete_blob(doc["storage_path"])
        else:
            abs_path = os.path.join(get_uploads_dir(), doc["storage_path"])
            if os.path.exists(abs_path):
                try:
                    os.remove(abs_path)
                except OSError:
                    pass
        conn.execute("DELETE FROM documents WHERE id = ? AND user_id = ?", (document_id, user.user_id))

    return {"deleted": True, "id": document_id}
