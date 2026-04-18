from app.lib import llm


def test_run_agent_uses_tavily_tool_and_records_observation(monkeypatch):
    monkeypatch.setattr(llm.settings, "K2THINK_API_KEY", "test-key")

    responses = iter([
        "Thought: I need external product details.\nAction: tavily_search\nAction Input: Greek yogurt plain nutrition facts",
        'Final Answer: {"metabolic_risk_score": 22}',
    ])
    monkeypatch.setattr(llm, "_read_streamed_completion", lambda payload: next(responses))
    monkeypatch.setattr(llm, "tavilySearch", lambda query: "Summary: Greek yogurt is high in protein and relatively low in sugar.")

    result = llm.run_agent("Score Greek yogurt.", max_iterations=5)

    assert result.final_answer == '{"metabolic_risk_score": 22}'
    assert len(result.steps) == 1
    assert result.steps[0].action == "tavily_search"
    assert "Greek yogurt is high in protein" in result.steps[0].observation
    assert "Observation: Summary: Greek yogurt is high in protein" in result.scratchpad


def test_run_agent_falls_back_to_model_answer_when_tool_fails(monkeypatch):
    monkeypatch.setattr(llm.settings, "K2THINK_API_KEY", "test-key")

    responses = iter([
        "Thought: I should check recent facts.\nAction: tavily_search\nAction Input: latest nutrition facts",
        "Final Answer: Use conservative assumptions and answer without the tool.",
    ])
    monkeypatch.setattr(llm, "_read_streamed_completion", lambda payload: next(responses))
    monkeypatch.setattr(llm, "tavilySearch", lambda query: (_ for _ in ()).throw(RuntimeError("boom")))

    result = llm.run_agent("Answer safely.", max_iterations=5)

    assert result.final_answer == "Use conservative assumptions and answer without the tool."
    assert len(result.steps) == 1
    assert result.steps[0].observation == "Tool error: boom"
