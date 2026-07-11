from app.services.sign_planner import SignPlanner


def test_sign_planner_uses_dictionary_and_longest_phrase_match() -> None:
    planner = SignPlanner()

    result = planner.plan("السّلام عليكم أنا أريد ماء")

    assert result["normalized_text"] == "السلام عليكم انا اريد ماء"
    assert result["gloss_sequence"] == ["HELLO", "I", "WANT", "WATER"]
    assert result["missing_tokens"] == []


def test_sign_planner_reports_missing_tokens_without_breaking_known_glosses() -> None:
    planner = SignPlanner()

    result = planner.plan("مرحبا صديقي")

    assert result["gloss_sequence"] == ["HELLO"]
    assert result["missing_tokens"] == ["صديقي"]


def test_sign_planner_maps_going_to_school_and_ignores_preposition_stopwords() -> None:
    planner = SignPlanner()

    result = planner.plan("انا اريد الذهاب الى المدرسة")

    assert result["gloss_sequence"] == ["I", "WANT", "GO", "SCHOOL"]
    assert result["missing_tokens"] == []


def test_sign_planner_maps_colloquial_want_and_go_to_school() -> None:
    planner = SignPlanner()

    result = planner.plan("أنا عايز أروح المدرسة")

    assert result["gloss_sequence"] == ["I", "WANT", "GO", "SCHOOL"]
    assert result["missing_tokens"] == []
