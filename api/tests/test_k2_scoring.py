from app.scoring import gemini


def test_parse_k2_response_json():
    result = gemini._parse_score_response(
        '{"metabolic_risk_score": 67, "glycemic_impact": "high", "reasoning": "High added sugar and refined carbs raise glycemic load."}'
    )
    assert result.metabolic_risk_score == 67
    assert result.glycemic_impact == "high"
    assert "glycemic load" in result.reasoning


def test_parse_k2_response_with_trailing_text():
    result = gemini._parse_score_response(
        '{"metabolic_risk_score": 41, "glycemic_impact": "medium", "reasoning": "Portion size and starch content produce a moderate glycemic response."}\n'
        "Here is a second attempt that should be ignored."
    )
    assert result.metabolic_risk_score == 41
    assert result.glycemic_impact == "medium"


def test_parse_k2_response_with_multiple_json_objects():
    result = gemini._parse_score_response(
        '{"metabolic_risk_score": 28, "glycemic_impact": "low", "reasoning": "Fiber and protein help blunt glucose spikes."}\n'
        '{"metabolic_risk_score": 82, "glycemic_impact": "high", "reasoning": "This second object should not win."}'
    )
    assert result.metabolic_risk_score == 28
    assert result.glycemic_impact == "low"


def test_reasoning_placeholder_is_rejected():
    result = gemini._parse_score_response(
        '{"metabolic_risk_score": 72, "glycemic_impact": "high", "reasoning": "This food is ..."}'
    )
    try:
        gemini._validated_score_result(result)
    except ValueError as exc:
        assert "Incomplete reasoning" in str(exc)
    else:
        raise AssertionError("Expected placeholder reasoning to be rejected")


def test_score_food_uses_streamed_k2_response(monkeypatch):
    monkeypatch.setattr(gemini.settings, "K2THINK_API_KEY", "test-key")
    monkeypatch.setattr(gemini.settings, "K2THINK_MODEL", "test-model")
    monkeypatch.setattr(
        gemini,
        "_read_streamed_completion",
        lambda payload: '{"metabolic_risk_score": 22, "glycemic_impact": "low", "reasoning": "High fiber and protein keep glucose response lower."}',
    )

    result = gemini.score_food("Greek Yogurt Plain", quantity=1.0, profile={"baseline_A1C": 5.8})

    assert result.metabolic_risk_score == 22
    assert result.glycemic_impact == "low"
    assert result.model_version == "test-model"


def test_score_food_falls_back_when_k2_errors(monkeypatch):
    monkeypatch.setattr(gemini.settings, "K2THINK_API_KEY", "test-key")
    monkeypatch.setattr(gemini, "_read_streamed_completion", lambda payload: (_ for _ in ()).throw(RuntimeError("boom")))

    result = gemini.score_food("Coca-Cola 12oz")

    assert result.model_version == "heuristic-v1"
    assert result.glycemic_impact == "high"


def test_score_food_retries_after_placeholder_reasoning(monkeypatch):
    monkeypatch.setattr(gemini.settings, "K2THINK_API_KEY", "test-key")
    monkeypatch.setattr(gemini.settings, "K2THINK_MODEL", "test-model")

    responses = iter([
        '{"metabolic_risk_score": 55, "glycemic_impact": "medium", "reasoning": "This food is ..."}',
        '{"metabolic_risk_score": 61, "glycemic_impact": "medium", "reasoning": "The refined starch and portion size suggest a moderate post-meal glucose rise."}',
    ])
    monkeypatch.setattr(gemini, "_read_streamed_completion", lambda payload: next(responses))

    result = gemini.score_food("French fries")

    assert result.model_version == "test-model"
    assert result.metabolic_risk_score == 61
    assert "moderate post-meal glucose rise" in result.reasoning
