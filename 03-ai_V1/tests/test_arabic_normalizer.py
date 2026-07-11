from app.services.arabic_normalizer import ArabicNormalizer


def test_normalize_removes_diacritics_alef_tatweel_punctuation_and_spaces() -> None:
    normalizer = ArabicNormalizer()

    result = normalizer.normalize("  إِنَّ   آلسَّلَامُــ، عليكم!!!  ")

    assert result == "ان السلام عليكم"


def test_tokenize_returns_normalized_tokens() -> None:
    normalizer = ArabicNormalizer()

    result = normalizer.tokenize("أريدُ   مـاءً؟")

    assert result == ["اريد", "ماء"]
