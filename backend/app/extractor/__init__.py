"""Zero-cost document extraction package."""

from .reader import extract_text_from_file
from .parser import detect_form_type, parse_document

__all__ = ["extract_text_from_file", "parse_document", "detect_form_type"]
