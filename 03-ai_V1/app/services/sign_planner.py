from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.services.arabic_normalizer import ArabicNormalizer


ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_DICTIONARY_PATH = ROOT_DIR / "data" / "dictionary.json"
DEFAULT_STOPWORDS = frozenset({"الى", "إلى", "في", "من", "على", "ال"})


@dataclass(frozen=True)
class DictionaryEntry:
    phrase: str
    glosses: tuple[str, ...]


class SignPlanner:
    def __init__(
        self,
        dictionary_path: Path = DEFAULT_DICTIONARY_PATH,
        normalizer: ArabicNormalizer | None = None,
        stopwords: set[str] | frozenset[str] = DEFAULT_STOPWORDS,
    ) -> None:
        self.dictionary_path = dictionary_path
        self.normalizer = normalizer or ArabicNormalizer()
        self.stopwords = {self.normalizer.normalize(stopword) for stopword in stopwords}
        self.entries = self._load_dictionary(dictionary_path)
        self.max_phrase_length = max((len(key.split()) for key in self.entries), default=1)

    def plan(self, text: str) -> dict[str, Any]:
        normalized_text = self.normalizer.normalize(text)
        tokens = normalized_text.split() if normalized_text else []
        gloss_sequence: list[str] = []
        items: list[dict[str, Any]] = []
        missing_tokens: list[str] = []

        index = 0
        while index < len(tokens):
            match = self._longest_match(tokens, index)
            if match is None:
                token = tokens[index]
                if token in self.stopwords:
                    index += 1
                    continue
                missing_tokens.append(token)
                items.append({"text": token, "glosses": [], "source": "missing"})
                index += 1
                continue

            phrase, entry = match
            glosses = list(entry.glosses)
            gloss_sequence.extend(glosses)
            items.append({"text": phrase, "glosses": glosses, "source": "dictionary"})
            index += len(phrase.split())

        return {
            "normalized_text": normalized_text,
            "gloss_sequence": gloss_sequence,
            "items": items,
            "missing_tokens": missing_tokens,
            "strategy": "dictionary_longest_phrase_match_v1",
        }

    def _longest_match(self, tokens: list[str], start: int) -> tuple[str, DictionaryEntry] | None:
        max_length = min(self.max_phrase_length, len(tokens) - start)
        for length in range(max_length, 0, -1):
            phrase = " ".join(tokens[start : start + length])
            entry = self.entries.get(phrase)
            if entry:
                return phrase, entry
        return None

    def _load_dictionary(self, dictionary_path: Path) -> dict[str, DictionaryEntry]:
        if not dictionary_path.exists():
            raise FileNotFoundError(f"Dictionary file not found: {dictionary_path}")

        raw_entries = json.loads(dictionary_path.read_text(encoding="utf-8"))
        entries: dict[str, DictionaryEntry] = {}
        for phrase, value in raw_entries.items():
            normalized_phrase = self.normalizer.normalize(phrase)
            glosses = self._extract_glosses(value)
            if normalized_phrase and glosses:
                entries[normalized_phrase] = DictionaryEntry(
                    phrase=normalized_phrase,
                    glosses=tuple(glosses),
                )
        return entries

    @staticmethod
    def _extract_glosses(value: Any) -> list[str]:
        if isinstance(value, str):
            return [value]
        if isinstance(value, list):
            return [str(item) for item in value]
        if isinstance(value, dict):
            if "glosses" in value and isinstance(value["glosses"], list):
                return [str(item) for item in value["glosses"]]
            if "gloss" in value:
                return [str(value["gloss"])]
        return []
