"""Secure file upload handling for invoice attachments."""

import os
import uuid
from pathlib import Path

from flask import current_app
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

# File signature (magic bytes) checks for basic content validation
MAGIC_SIGNATURES = {
    "pdf": (b"%PDF",),
    "png": (b"\x89PNG\r\n\x1a\n",),
    "jpg": (b"\xff\xd8\xff",),
    "jpeg": (b"\xff\xd8\xff",),
}


def allowed_extension(filename: str) -> str | None:
    if not filename or "." not in filename:
        return None
    ext = filename.rsplit(".", 1)[1].lower()
    allowed = current_app.config.get("ALLOWED_EXTENSIONS", {"pdf", "png", "jpg", "jpeg"})
    return ext if ext in allowed else None


def _matches_magic_bytes(file_storage: FileStorage, ext: str) -> bool:
    signatures = MAGIC_SIGNATURES.get(ext)
    if not signatures:
        return False
    pos = file_storage.stream.tell()
    header = file_storage.stream.read(16)
    file_storage.stream.seek(pos)
    return any(header.startswith(sig) for sig in signatures)


def save_invoice_attachment(file_storage: FileStorage) -> tuple[str | None, str | None, str | None]:
    """Validate and safely store an uploaded invoice document.

    Returns: (stored_filename, original_safe_name, error_message)
    """
    if not file_storage or not file_storage.filename:
        return None, None, "No file selected."

    original_name = secure_filename(file_storage.filename)
    if not original_name:
        return None, None, "Invalid file name."

    ext = allowed_extension(original_name)
    if not ext:
        return None, None, "Only PDF, PNG, JPG, and JPEG files are allowed."

    if not _matches_magic_bytes(file_storage, ext):
        return (
            None,
            None,
            f"File content does not match the .{ext} format.",
        )

    upload_dir = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    upload_dir.mkdir(parents=True, exist_ok=True)

    stored_filename = f"{uuid.uuid4().hex}.{ext}"
    destination = (upload_dir / stored_filename).resolve()

    # Prevent path traversal
    if upload_dir not in destination.parents:
        return None, None, "Invalid upload destination."

    file_storage.save(str(destination))
    return stored_filename, original_name, None


def delete_stored_attachment(stored_filename: str | None) -> None:
    """Safely remove a stored attachment file if it exists inside UPLOAD_FOLDER."""
    if not stored_filename:
        return
    upload_dir = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    target = (upload_dir / os.path.basename(stored_filename)).resolve()
    if upload_dir in target.parents and target.is_file():
        try:
            target.unlink()
        except OSError:
            pass


def resolve_attachment_path(stored_filename: str) -> tuple[Path | None, str | None]:
    """Resolve and verify an attachment path strictly inside UPLOAD_FOLDER."""
    safe_name = os.path.basename(stored_filename)
    upload_dir = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    target = (upload_dir / safe_name).resolve()
    if upload_dir not in target.parents or not target.is_file():
        return None, None
    return upload_dir, safe_name
