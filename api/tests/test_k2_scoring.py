import pytest

from app.lib import llm
from app.scoring import gemini
from app.scoring import pipeline


@pytest.fixture(autouse=True)
def _clear_score_cache():
    gemini._score_cache.clear()
    yield
    gemini._score_cache.clear()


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


def test_parse_image_response_accepts_single_item_shape():
    payload = '{"name":"red apple","quantity":1,"serving_unit":"piece"}'
    result = gemini._parse_image_response(payload)
    assert result.item_name == "red apple"
    assert result.is_food is True
    assert result.confidence > 0
    assert result.items[0].serving_unit == "piece"


def test_parse_image_response_strips_json_code_fence():
    payload = (
        '{"is_food":true,"confidence":0.9,"items":[{"name":"Pineapple","quantity":1.0,'
        '"serving_unit":"cup"}],"serving_unit":null,"notes":null,"ingredients":[],"ocr_text":null}'
    )
    fenced = "```json\n" + payload + "\n```"
    result = gemini._parse_image_response(fenced)
    assert result.item_name == "Pineapple"


def test_infer_item_name_from_context_accepts_markdown_observed_line():
    ctx = "**Observed item(s):** Whole fresh pineapple, sliced\nVisible text: none\n"
    assert pipeline.infer_item_name_from_context(ctx) == "Whole fresh pineapple"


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


def test_not_food_placeholder_reasoning_is_retried():
    with pytest.raises(ValueError, match="template placeholder"):
        gemini._parse_score_response(
            '{"not_food": true, "reasoning": "<one sentence why it is not a food or drink>"}'
        )

    with pytest.raises(ValueError, match="template placeholder"):
        gemini._parse_score_response(
            '{"not_food": true, "reasoning": "one concise sentence why it is not a food or drink"}'
        )


def test_score_food_uses_chat_response(monkeypatch):
    monkeypatch.setattr(gemini.settings, "K2THINK_API_KEY", "test-key")
    monkeypatch.setattr(gemini.settings, "K2THINK_MODEL", "test-model")
    monkeypatch.setattr(gemini.settings, "K2THINK_USE_AGENT", False)

    async def _fake_chat(_prompt: str) -> str:
        return '{"metabolic_risk_score": 22, "glycemic_impact": "low", "reasoning": "High fiber and protein keep glucose response lower."}'

    monkeypatch.setattr(gemini, "_k2_chat_json", _fake_chat)

    result = gemini.score_food("Greek Yogurt Plain", quantity=1.0, profile={"baseline_A1C": 5.8})

    assert result.metabolic_risk_score == 22
    assert result.glycemic_impact == "low"
    assert result.model_version == "test-model"


def test_score_food_uses_agent_when_flag_enabled(monkeypatch):
    monkeypatch.setattr(gemini.settings, "K2THINK_API_KEY", "test-key")
    monkeypatch.setattr(gemini.settings, "K2THINK_MODEL", "test-model")
    monkeypatch.setattr(gemini.settings, "K2THINK_USE_AGENT", True)
    monkeypatch.setattr(
        gemini,
        "run_agent",
        lambda prompt, max_iterations=3: llm.AgentRunResult(
            final_answer='{"metabolic_risk_score": 22, "glycemic_impact": "low", "reasoning": "High fiber and protein keep glucose response lower."}',
            scratchpad="",
        ),
    )

    result = gemini.score_food("Greek Yogurt Agent", quantity=1.0, profile={"baseline_A1C": 5.8})

    assert result.metabolic_risk_score == 22
    assert result.model_version == "test-model"


def test_prompt_includes_vision_evidence():
    prompt = gemini._prompt(
        item_name="CELSIUS Sparkling Orange",
        sku=None,
        quantity=1.0,
        profile={"baseline_A1C": 6.2},
        evidence={"vision_ocr_text": "CELSIUS", "vision_ingredients": ["sucralose", "green tea extract"]},
    )
    assert "Additional evidence from image/OCR" in prompt
    assert "vision_ocr_text" in prompt
    assert "CELSIUS" in prompt


def test_score_food_falls_back_when_k2_errors(monkeypatch):
    monkeypatch.setattr(gemini.settings, "K2THINK_API_KEY", "test-key")
    monkeypatch.setattr(gemini.settings, "K2THINK_USE_AGENT", False)

    async def _boom(_prompt: str) -> str:
        raise RuntimeError("boom")

    monkeypatch.setattr(gemini, "_k2_chat_json", _boom)

    result = gemini.score_food("Coca-Cola 12oz")

    assert result.model_version == "heuristic-v1"
    assert result.glycemic_impact == "high"


def test_effective_confidence_penalizes_generic_labels():
    result = gemini.FoodImageResult(
        item_name="Coffee",
        quantity=1.0,
        reasoning="Black coffee",
        model_version="gemma4:e4b",
        is_food=True,
        confidence=0.95,
        items=[gemini.FoodImageItemResult(name="Coffee", quantity=1.0, serving_unit="cup")],
        serving_unit="cup",
        notes="Black coffee",
        ingredients=[],
        ocr_text="Coffee",
    )
    effective, reasons = gemini.compute_effective_vision_confidence(result)
    assert effective <= 0.42
    assert "generic-label" in reasons


def test_effective_confidence_penalizes_hint_mismatch():
    result = gemini.FoodImageResult(
        item_name="Coffee",
        quantity=1.0,
        reasoning="Black coffee",
        model_version="gemma4:e4b",
        is_food=True,
        confidence=0.95,
        items=[gemini.FoodImageItemResult(name="Coffee", quantity=1.0, serving_unit="cup")],
        serving_unit="cup",
        notes="Black coffee",
        ingredients=[],
        ocr_text="Coffee",
    )
    effective, reasons = gemini.compute_effective_vision_confidence(result, item_hint="pineapple")
    assert effective <= 0.35
    assert "hint-mismatch" in reasons


def test_score_food_retries_after_placeholder_reasoning(monkeypatch):
    monkeypatch.setattr(gemini.settings, "K2THINK_API_KEY", "test-key")
    monkeypatch.setattr(gemini.settings, "K2THINK_MODEL", "test-model")
    monkeypatch.setattr(gemini.settings, "K2THINK_USE_AGENT", False)
    monkeypatch.setattr(gemini.settings, "K2THINK_MAX_RETRIES", 1)

    responses = iter([
        '{"metabolic_risk_score": 55, "glycemic_impact": "medium", "reasoning": "This food is ..."}',
        '{"metabolic_risk_score": 61, "glycemic_impact": "medium", "reasoning": "The refined starch and portion size suggest a moderate post-meal glucose rise."}',
    ])

    async def _fake_chat(_prompt: str) -> str:
        return next(responses)

    monkeypatch.setattr(gemini, "_k2_chat_json", _fake_chat)

    result = gemini.score_food("French fries")

    assert result.model_version == "test-model"
    assert result.metabolic_risk_score == 61
    assert "moderate post-meal glucose rise" in result.reasoning


@pytest.mark.asyncio
async def test_scan_food_image_uses_multimodal_response(monkeypatch):
    async def _fake_vision(**_kwargs) -> str:
        return (
            '{"is_food":true,"confidence":0.85,"items":[{"name":"Avocado toast","quantity":1.5,'
            '"serving_unit":"serving"}],"serving_unit":"serving","notes":"Toast slice with avocado spread is visible."}'
        )

    monkeypatch.setattr(gemini, "_call_vision_chat", _fake_vision)

    result = await gemini.scan_food_image(
        image_bytes=b"test-image",
        mime_type="image/jpeg",
        profile={"baseline_A1C": 5.8},
        item_hint="breakfast toast",
    )

    assert result.item_name == "Avocado toast"
    assert result.quantity == 1.5
    assert result.confidence == 0.85
    assert result.model_version == gemini._active_vision_model_name()


@pytest.mark.asyncio
async def test_scan_food_image_falls_back_when_ollama_errors(monkeypatch):
    async def _raise_vision(**_kwargs) -> str:
        raise RuntimeError("ollama down")

    monkeypatch.setattr(gemini, "_call_vision_chat", _raise_vision)

    result = await gemini.scan_food_image(
        image_bytes=b"test-image",
        mime_type="image/jpeg",
        item_hint="protein shake",
    )

    assert result.item_name == "protein shake"
    assert result.confidence == 0.0
    assert result.model_version == "heuristic-v1"


@pytest.mark.asyncio
async def test_score_food_sync_wrapper_works_inside_running_loop(monkeypatch):
    async def _fake_score_food_async(*_args, **_kwargs):
        return gemini.FoodScoreResult(
            metabolic_risk_score=31,
            glycemic_impact="low",
            reasoning="Stubbed result from async scorer.",
            model_version="test-model",
        )

    monkeypatch.setattr(gemini, "score_food_async", _fake_score_food_async)

    result = gemini.score_food("Loop-safe item")

    assert result.metabolic_risk_score == 31
    assert result.glycemic_impact == "low"
    assert result.model_version == "test-model"
