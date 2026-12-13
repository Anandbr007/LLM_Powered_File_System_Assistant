"""fs_tools.py - File system tools for an LLM-powered resume assistant.

Four tools, each returning plain JSON-serialisable data and never raising:

    read_file(filepath)              -> dict   (PDF / TXT / DOCX text + metadata)
    list_files(directory, extension) -> list   (name, size, modified date)
    write_file(filepath, content)    -> dict   (creates parent directories)
    search_in_file(filepath, keyword)-> dict   (case-insensitive, with context)

Errors are reported as ``{"success": False, "error": "..."}`` so an LLM can
read the message and recover instead of crashing the program.
"""

from __future__ import annotations

import os
import re
from datetime import datetime
from pathlib import Path

SUPPORTED_READ_EXTENSIONS = {".pdf", ".txt", ".docx", ".md"}
MAX_CONTENT_CHARS = 20_000  # cap what we return so we don't flood an LLM context


# --------------------------------------------------------------------------- #
# Internal helpers
# --------------------------------------------------------------------------- #
def _error(message: str, **extra) -> dict:
    return {"success": False, "error": message, **extra}


def _iso(timestamp: float) -> str:
    return datetime.fromtimestamp(timestamp).isoformat(timespec="seconds")


def _extract_text(path: Path) -> tuple[str, dict]:
    """Return (text, extra_metadata) for a supported file. May raise."""
    ext = path.suffix.lower()
    if ext in (".txt", ".md"):
        try:
            return path.read_text(encoding="utf-8"), {}
        except UnicodeDecodeError:
            return path.read_text(encoding="latin-1"), {"encoding": "latin-1"}

    if ext == ".pdf":
        from pypdf import PdfReader  # lazy import: only needed for PDFs

        reader = PdfReader(str(path))
        if reader.is_encrypted:
            raise ValueError("PDF is encrypted/password-protected")
        pages = [(page.extract_text() or "") for page in reader.pages]
        return "\n".join(pages), {"pages": len(reader.pages)}

    if ext == ".docx":
        import docx  # python-docx

        document = docx.Document(str(path))
        parts = [p.text for p in document.paragraphs]
        for table in document.tables:  # resumes often use tables for layout
            for row in table.rows:
                parts.append(" | ".join(cell.text.strip() for cell in row.cells))
        return "\n".join(parts), {"paragraphs": len(document.paragraphs)}

    raise ValueError(
        f"Unsupported file type '{ext}'. Supported: {sorted(SUPPORTED_READ_EXTENSIONS)}"
    )


def _load(filepath: str) -> tuple[Path | None, str | None, dict | None, dict | None]:
    """Validate + extract. Returns (path, text, extra, error_dict)."""
    if not isinstance(filepath, str) or not filepath.strip():
        return None, None, None, _error("filepath must be a non-empty string")
    path = Path(filepath).expanduser()
    if not path.exists():
        return None, None, None, _error(f"File not found: {filepath}", filepath=filepath)
    if not path.is_file():
        return None, None, None, _error(f"Not a file: {filepath}", filepath=filepath)
    try:
        text, extra = _extract_text(path)
    except PermissionError:
        return None, None, None, _error(f"Permission denied: {filepath}", filepath=filepath)
    except Exception as exc:  # corrupt PDF, bad DOCX zip, unsupported type, ...
        return None, None, None, _error(
            f"Could not read {path.name}: {exc}", filepath=filepath
        )
    return path, text, extra, None


# --------------------------------------------------------------------------- #
# Tool 1: read_file
# --------------------------------------------------------------------------- #
def read_file(filepath: str) -> dict:
    """Read a resume (PDF, TXT, DOCX) and return its text plus metadata.

    Returns:
        On success: {"success": True, "filepath", "content", "truncated",
                     "metadata": {name, extension, size_bytes, modified,
                                  char_count, word_count, ...}}
        On failure: {"success": False, "error": "..."}
    """
    path, text, extra, err = _load(filepath)
    if err:
        return err
    stat = path.stat()
    truncated = len(text) > MAX_CONTENT_CHARS
    return {
        "success": True,
        "filepath": str(path),
        "content": text[:MAX_CONTENT_CHARS],
        "truncated": truncated,
        "metadata": {
            "name": path.name,
            "extension": path.suffix.lower(),
            "size_bytes": stat.st_size,
            "modified": _iso(stat.st_mtime),
            "char_count": len(text),
            "word_count": len(text.split()),
            **extra,
        },
    }


# --------------------------------------------------------------------------- #
# Tool 2: list_files
# --------------------------------------------------------------------------- #
def list_files(directory: str, extension: str | None = None) -> list:
    """List files in a directory (non-recursive), optionally filtered by extension.

    Args:
        directory: Folder to list.
        extension: e.g. ".pdf" or "pdf" (case-insensitive). None = all files.

    Returns:
        A list of {"name", "path", "size_bytes", "modified"} sorted by name.
        On error, a single-item list: [{"success": False, "error": "..."}].
    """
    path = Path(directory).expanduser() if isinstance(directory, str) else None
    if path is None or not path.exists():
        return [_error(f"Directory not found: {directory}")]
    if not path.is_dir():
        return [_error(f"Not a directory: {directory}")]

    wanted = None
    if extension:
        wanted = extension.lower()
        if not wanted.startswith("."):
            wanted = "." + wanted

    results = []
    try:
        for entry in sorted(path.iterdir(), key=lambda p: p.name.lower()):
            if not entry.is_file() or entry.name.startswith("."):
                continue
            if wanted and entry.suffix.lower() != wanted:
                continue
            stat = entry.stat()
            results.append(
                {
                    "name": entry.name,
                    "path": str(entry),
                    "size_bytes": stat.st_size,
                    "modified": _iso(stat.st_mtime),
                }
            )
    except PermissionError:
        return [_error(f"Permission denied: {directory}")]
    return results


# --------------------------------------------------------------------------- #
# Tool 3: write_file
# --------------------------------------------------------------------------- #
def write_file(filepath: str, content: str) -> dict:
    """Write text to a file, creating parent directories as needed.

    Overwrites an existing file. Only text output is supported (use .txt/.md).
    """
    if not isinstance(filepath, str) or not filepath.strip():
        return _error("filepath must be a non-empty string")
    if not isinstance(content, str):
        return _error("content must be a string")
    path = Path(filepath).expanduser()
    if path.suffix.lower() in (".pdf", ".docx"):
        return _error(
            "write_file only writes plain text; use a .txt or .md filename instead",
            filepath=filepath,
        )
    if path.is_dir():
        return _error(f"Path is a directory: {filepath}", filepath=filepath)
    try:
        existed = path.exists()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    except PermissionError:
        return _error(f"Permission denied: {filepath}", filepath=filepath)
    except OSError as exc:
        return _error(f"Could not write {filepath}: {exc}", filepath=filepath)
    return {
        "success": True,
        "filepath": str(path),
        "bytes_written": len(content.encode("utf-8")),
        "overwritten": existed,
    }


# --------------------------------------------------------------------------- #
# Tool 4: search_in_file
# --------------------------------------------------------------------------- #
def search_in_file(filepath: str, keyword: str, context_chars: int = 60) -> dict:
    """Case-insensitive keyword search with surrounding context.

    Returns:
        {"success": True, "filepath", "keyword", "match_count",
         "matches": [{"line": int, "position": int, "context": str}]}
    ``position`` is the character offset of the match in the extracted text.
    """
    if not isinstance(keyword, str) or not keyword.strip():
        return _error("keyword must be a non-empty string")
    path, text, _extra, err = _load(filepath)
    if err:
        return err

    matches = []
    for m in re.finditer(re.escape(keyword), text, flags=re.IGNORECASE):
        start = max(0, m.start() - context_chars)
        end = min(len(text), m.end() + context_chars)
        snippet = text[start:end].replace("\n", " ").strip()
        matches.append(
            {
                "line": text.count("\n", 0, m.start()) + 1,
                "position": m.start(),
                "context": ("..." if start > 0 else "") + snippet + ("..." if end < len(text) else ""),
            }
        )
    return {
        "success": True,
        "filepath": str(path),
        "keyword": keyword,
        "match_count": len(matches),
        "matches": matches[:50],  # keep tool output bounded
    }
