from enum import StrEnum

from app.parsers.base import ParseResult


class ConfidenceLevel(StrEnum):
    A = "A"
    B = "B"
    C = "C"
    D = "D"


def assign_confidence(result: ParseResult) -> tuple[ConfidenceLevel, str]:
    text_length = len(result.source_text.strip())
    if result.error_code:
        if result.title:
            return ConfidenceLevel.C, "Only metadata was recovered after parsing failed."
        return ConfidenceLevel.D, "No reusable source content was recovered."
    if text_length >= 500:
        return ConfidenceLevel.A, "Substantial source text was recovered directly."
    if text_length >= 80:
        return ConfidenceLevel.B, "Partial source text was recovered."
    if result.title or text_length:
        return ConfidenceLevel.C, "Only a small amount of source content was recovered."
    return ConfidenceLevel.D, "No reusable source content was recovered."
