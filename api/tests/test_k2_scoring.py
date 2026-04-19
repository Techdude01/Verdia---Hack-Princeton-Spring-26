import pytest

from app.lib import llm
from app.scoring import gemini


def test_parse_k2_response_json():
    result = gemini._parse_score_response(
        '{"metabolic_risk_score": 67, "glycemic_impact": "high", "reasoning": "High added sugar and refined carbs raise glycemic load."}'
    )
    assert result.metabolic_risk_score == 67
    assert result.glycemic_impact == "high"
    assert "glycemic load" in result.reasoning


def test_parse_image_response_json():
    result = gemini._parse_image_response(
        (
            '{"is_food":true,"confidence":0.92,"items":[{"name":"Chicken Caesar Salad","quantity":1.0,'
            '"serving_unit":"bowl"}],"serving_unit":"bowl","notes":"Visible leafy greens and grilled chicken."}'
        )
    )
    assert result.item_name == "Chicken Caesar Salad"
    assert result.quantity == 1.0
    assert result.is_food is True
    assert result.confidence == 0.92
    assert result.items[0].serving_unit == "bowl"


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


def test_score_food_uses_agent_final_answer(monkeypatch):
    monkeypatch.setattr(gemini.settings, "K2THINK_API_KEY", "test-key")
    monkeypatch.setattr(gemini.settings, "K2THINK_MODEL", "test-model")
    monkeypatch.setattr(
        gemini,
        "run_agent",
        lambda prompt, max_iterations=5: llm.AgentRunResult(
            final_answer='{"metabolic_risk_score": 22, "glycemic_impact": "low", "reasoning": "High fiber and protein keep glucose response lower."}',
            scratchpad="",
        ),
    )

    result = gemini.score_food("Greek Yogurt Plain", quantity=1.0, profile={"baseline_A1C": 5.8})

    assert result.metabolic_risk_score == 22
    assert result.glycemic_impact == "low"
    assert result.model_version == "test-model"


def test_score_food_falls_back_when_k2_errors(monkeypatch):
    monkeypatch.setattr(gemini.settings, "K2THINK_API_KEY", "test-key")
    monkeypatch.setattr(gemini, "run_agent", lambda prompt, max_iterations=5: (_ for _ in ()).throw(RuntimeError("boom")))

    result = gemini.score_food("Coca-Cola 12oz")

    assert result.model_version == "heuristic-v1"
    assert result.glycemic_impact == "high"


def test_score_food_retries_after_placeholder_reasoning(monkeypatch):
    monkeypatch.setattr(gemini.settings, "K2THINK_API_KEY", "test-key")
    monkeypatch.setattr(gemini.settings, "K2THINK_MODEL", "test-model")

    responses = iter([
        llm.AgentRunResult(
            final_answer='{"metabolic_risk_score": 55, "glycemic_impact": "medium", "reasoning": "This food is ..."}',
            scratchpad="",
        ),
        llm.AgentRunResult(
            final_answer='{"metabolic_risk_score": 61, "glycemic_impact": "medium", "reasoning": "The refined starch and portion size suggest a moderate post-meal glucose rise."}',
            scratchpad="",
        ),
    ])
    monkeypatch.setattr(gemini, "run_agent", lambda prompt, max_iterations=5: next(responses))

    result = gemini.score_food("French fries")

    assert result.model_version == "test-model"
    assert result.metabolic_risk_score == 61
    assert "moderate post-meal glucose rise" in result.reasoning


@pytest.mark.asyncio
async def test_scan_food_image_uses_multimodal_response(monkeypatch):
    monkeypatch.setattr(gemini.settings, "OLLAMA_VISION_MODEL", "gemma3:test")

    async def _fake_ollama(prompt: str, image_bytes: bytes) -> str:
        return (
            '{"is_food":true,"confidence":0.85,"items":[{"name":"Avocado toast","quantity":1.5,'
            '"serving_unit":"serving"}],"serving_unit":"serving","notes":"Toast slice with avocado spread is visible."}'
        )

    monkeypatch.setattr(gemini, "_ollama_vision_chat", _fake_ollama)

    result = await gemini.scan_food_image(
        image_bytes=b"test-image",
        mime_type="image/jpeg",
        profile={"baseline_A1C": 5.8},
        item_hint="breakfast toast",
    )

    assert result.item_name == "Avocado toast"
    assert result.quantity == 1.5
    assert result.confidence == 0.85
    assert result.model_version == "gemma3:test"


@pytest.mark.asyncio
async def test_scan_food_image_falls_back_when_ollama_errors(monkeypatch):
    async def _raise_ollama(prompt: str, image_bytes: bytes) -> str:
        raise RuntimeError("ollama down")

    monkeypatch.setattr(gemini, "_ollama_vision_chat", _raise_ollama)

    result = await gemini.scan_food_image(
        image_bytes=b"test-image",
        mime_type="image/jpeg",
        item_hint="protein shake",
    )

    assert result.item_name == "protein shake"
    assert result.confidence == 0.0
    assert result.model_version == "heuristic-v1"
