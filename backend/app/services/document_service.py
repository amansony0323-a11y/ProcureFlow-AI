import os
import re
import uuid
from pathlib import Path
from typing import Tuple
import pymupdf
from docx import Document as DocxDocument
from fastapi import UploadFile, HTTPException, status

from app.core.config import settings


class DocumentService:
    @staticmethod
    def validate_and_read(upload: UploadFile, content: bytes) -> Tuple[str, str, int]:
        """Validate extension, sanitize filename, and enforce max file size."""
        filename = os.path.basename(upload.filename or "document.txt")
        ext = Path(filename).suffix.lower()

        if ext not in settings.ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported file type '{ext}'. Allowed types: {', '.join(settings.ALLOWED_EXTENSIONS)}",
            )

        size_bytes = len(content)
        max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
        if size_bytes == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded file is empty.",
            )
        if size_bytes > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"File size ({size_bytes} bytes) exceeds {settings.MAX_UPLOAD_SIZE_MB} MB limit.",
            )

        safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", filename)
        return safe_name, ext, size_bytes

    @staticmethod
    def save_file(safe_name: str, content: bytes) -> str:
        os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
        unique_name = f"{uuid.uuid4().hex[:10]}_{safe_name}"
        dest = Path(settings.UPLOAD_DIR) / unique_name
        with open(dest, "wb") as f:
            f.write(content)
        return str(dest)

    @staticmethod
    def extract_text(file_path: str, ext: str) -> str:
        ext = ext.lower()
        if ext == ".txt":
            with open(file_path, "rb") as f:
                raw = f.read()
            try:
                return raw.decode("utf-8")
            except UnicodeDecodeError:
                return raw.decode("latin-1", errors="replace")

        if ext == ".pdf":
            text_parts = []
            with pymupdf.open(file_path) as doc:
                for page in doc:
                    text_parts.append(page.get_text("text"))
            return "\n".join(text_parts).strip()

        if ext == ".docx":
            doc = DocxDocument(file_path)
            lines = [p.text for p in doc.paragraphs if p.text.strip()]
            for table in doc.tables:
                for row in table.rows:
                    cells = [c.text.strip() for c in row.cells if c.text.strip()]
                    if cells:
                        lines.append(" | ".join(cells))
            return "\n".join(lines).strip()

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file extension '{ext}'.",
        )


document_service = DocumentService()
