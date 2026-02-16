# utils/text_processing.py
# Basic preprocessing of extracted text

import re

def preprocess_text(text):
    """
    Preprocess extracted text:
    - Remove excessive whitespace
    - Remove non-printable characters
    - Lowercase (optional)
    """
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"[^\x20-\x7E\u0600-\u06FF]", "", text)
    return text.strip()
