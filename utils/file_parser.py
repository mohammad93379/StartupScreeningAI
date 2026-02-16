# utils/file_parser.py
# Robust PDF text extractor:
# - Try PyMuPDF (fitz) first (recommended)
# - Fallback to pdfplumber while suppressing stderr noise
# - Final fallback to PyPDF2
# - Returns dict {filename: extracted_text or error message}

import os
import io
import sys
from typing import List, Dict

def extract_text_with_pymupdf(path: str) -> str:
    try:
        import fitz  # pymupdf
    except Exception as e:
        raise RuntimeError(f"PyMuPDF (fitz) not available: {e}")

    text_parts = []
    try:
        doc = fitz.open(path)
        for page in doc:
            text = page.get_text("text")  # plain text
            if text:
                text_parts.append(text)
        doc.close()
        return "\n".join(text_parts)
    except Exception as e:
        raise RuntimeError(f"PyMuPDF extraction failed: {e}")


def extract_text_with_pdfplumber(path: str) -> str:
    """
    Use pdfplumber but suppress noisy stderr messages from pdfminer.
    """
    try:
        import pdfplumber
    except Exception as e:
        raise RuntimeError(f"pdfplumber not available: {e}")

    # Redirect stderr temporarily to silence pdfminer warnings
    stderr = sys.stderr
    try:
        sys.stderr = io.StringIO()
        texts = []
        with pdfplumber.open(path) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text() or ""
                texts.append(page_text)
        return "\n".join(texts)
    except Exception as e:
        raise RuntimeError(f"pdfplumber extraction failed: {e}")
    finally:
        sys.stderr = stderr


def extract_text_with_pypdf2(path: str) -> str:
    try:
        from PyPDF2 import PdfReader
    except Exception as e:
        raise RuntimeError(f"PyPDF2 not available: {e}")

    try:
        reader = PdfReader(path)
        texts = []
        for page in reader.pages:
            try:
                texts.append(page.extract_text() or "")
            except Exception:
                texts.append("")
        return "\n".join(texts)
    except Exception as e:
        raise RuntimeError(f"PyPDF2 extraction failed: {e}")


def extract_text_from_files(file_paths: List[str]) -> Dict[str, str]:
    """
    Given a list of file paths, extract text robustly using multiple backends.
    Returns: dict mapping basename -> extracted_text (or an error message)
    """
    results = {}
    for path in file_paths:
        name = os.path.basename(path)
        # Try PyMuPDF first (best for complex PDFs)
        tried = []
        success = False
        for fn in (extract_text_with_pymupdf, extract_text_with_pdfplumber, extract_text_with_pypdf2):
            try:
                txt = fn(path)
                # small cleanup
                txt = txt.strip()
                if not txt:
                    # treat empty as a possible failure and continue fallbacks
                    tried.append((fn.__name__, "extracted empty text"))
                    continue
                results[name] = txt
                success = True
                break
            except Exception as e:
                tried.append((fn.__name__, str(e)))
                continue

        if not success:
            # If nothing worked, return the last error message (or concatenate)
            err_msgs = "; ".join([f"{t[0]}: {t[1]}" for t in tried])
            results[name] = f"[Error extracting text — attempts: {err_msgs}]"

    return results
