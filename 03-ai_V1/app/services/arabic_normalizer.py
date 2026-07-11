from __future__ import annotations

import re


class ArabicNormalizer:
    """Deterministic Arabic text cleanup for demo-friendly sign planning."""

    _diacritics_pattern = re.compile(
        "["
        "\u0610-\u061a"
        "\u064b-\u065f"
        "\u0670"
        "\u06d6-\u06ed"
        "]"
    )
    _tatweel_pattern = re.compile("\u0640+")
    _alef_pattern = re.compile("[إأآٱ]")
    _punctuation_pattern = re.compile(r"[،؛؟!\"#$%&'()*+,\-./:;<=>?@\[\]^_`{|}~“”‘’…]+")
    _space_pattern = re.compile(r"\s+")

    def normalize(self, text: str) -> str:
        cleaned = text.strip()
        cleaned = self._diacritics_pattern.sub("", cleaned)
        cleaned = self._tatweel_pattern.sub("", cleaned)
        cleaned = self._alef_pattern.sub("ا", cleaned)
        cleaned = self._punctuation_pattern.sub(" ", cleaned)
        cleaned = self._space_pattern.sub(" ", cleaned)
        return cleaned.strip()

    def tokenize(self, text: str) -> list[str]:
        normalized = self.normalize(text)
        if not normalized:
            return []
        return normalized.split(" ")
