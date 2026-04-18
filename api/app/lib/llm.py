from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from typing import Any

import httpx

from app.config import get_settings
from app.lib.tools.tavily import tavilySearch

log = logging.getLogger(__name__)
settings = get_settings()

AGENT_SYSTEM_PROMPT = """You are an autonomous agent using a reasoning loop.

Rules:

* Think step-by-step before acting
* Use tools when external information is required
* Never hallucinate facts when a tool can be used
* Be concise and efficient

Available tools:

* tavily_search: web search for real-time data

Output format:

Thought: ...
Action: ...
Action Input: ...
(or)
Final Answer: ..."""

FINAL_ANSWER_RE = re.compile(r"Final Answer:\s*(.+)", re.DOTALL)
THOUGHT_RE = re.compile(r"Thought:\s*(.+?)(?=\nAction:|\nFinal Answer:|\Z)", re.DOTALL)
ACTION_RE = re.compile(r"Action:\s*(.+?)(?=\nAction Input:|\nObservation:|\nFinal Answer:|\Z)", re.DOTALL)
ACTION_INPUT_RE = re.compile(r"Action Input:\s*(.+?)(?=\nObservation:|\nThought:|\nFinal Answer:|\Z)", re.DOTALL)


@dataclass
class AgentStep:
    thought: str
    action: str
    action_input: str
    observation: str


@dataclass
class AgentRunResult:
    final_answer: str
    scratchpad: str
    steps: list[AgentStep] = field(default_factory=list)


@dataclass
class AgentDecision:
    thought: str = ""
    action: str = ""
    action_input: str = ""
    final_answer: str = ""


def _extract_stream_text(event: dict[str, Any]) -> str:
    choices = event.get("choices") or []
    if not choices:
        return ""
    delta = choices[0].get("delta") or {}
    content = delta.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and isinstance(item.get("text"), str):
                parts.append(item["text"])
        return "".join(parts)
    return ""


def _read_streamed_completion(payload: dict[str, Any]) -> str:
    headers = {
        "Authorization": f"Bearer {settings.K2THINK_API_KEY}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    chunks: list[str] = []
    with httpx.stream(
        "POST",
        settings.K2THINK_API_URL,
        headers=headers,
        json=payload,
        timeout=45.0,
    ) as resp:
        resp.raise_for_status()
        for line in resp.iter_lines():
            if not line:
                continue
            line = line.strip()
            if line.startswith("data:"):
                line = line[5:].strip()
            if not line or line == "[DONE]":
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            text = _extract_stream_text(event)
            if text:
                chunks.append(text)
    return "".join(chunks).strip()


def _chat(messages: list[dict[str, str]], *, temperature: float = 0.2) -> str:
    payload = {
        "model": settings.K2THINK_MODEL,
        "stream": True,
        "temperature": temperature,
        "messages": messages,
    }
    return _read_streamed_completion(payload)


def _parse_agent_response(text: str) -> AgentDecision:
    final_match = FINAL_ANSWER_RE.search(text)
    if final_match:
        return AgentDecision(final_answer=final_match.group(1).strip())

    thought_match = THOUGHT_RE.search(text)
    action_match = ACTION_RE.search(text)
    action_input_match = ACTION_INPUT_RE.search(text)

    return AgentDecision(
        thought=(thought_match.group(1).strip() if thought_match else ""),
        action=(action_match.group(1).strip() if action_match else ""),
        action_input=(action_input_match.group(1).strip() if action_input_match else ""),
    )


def _normalize_action(action: str) -> str:
    return action.strip().lower().replace(" ", "_")


def _build_loop_messages(input_text: str, scratchpad: str) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": AGENT_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"Task:\n{input_text.strip()}\n\n"
                f"Scratchpad so far:\n{scratchpad or '(empty)'}\n\n"
                "Respond with either the next Thought/Action/Action Input block "
                "or Final Answer."
            ),
        },
    ]


def _build_final_messages(input_text: str, scratchpad: str) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": AGENT_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"Task:\n{input_text.strip()}\n\n"
                f"Scratchpad so far:\n{scratchpad or '(empty)'}\n\n"
                "Provide the best possible answer now. Reply using only:\n"
                "Final Answer: ..."
            ),
        },
    ]


def run_agent(input_text: str, *, max_iterations: int = 5) -> AgentRunResult:
    scratchpad = ""
    steps: list[AgentStep] = []

    for _ in range(max_iterations):
        response_text = _chat(_build_loop_messages(input_text, scratchpad))
        if not response_text:
            raise ValueError("Empty response from K2 Think agent loop")

        decision = _parse_agent_response(response_text)
        if decision.final_answer:
            return AgentRunResult(
                final_answer=decision.final_answer,
                scratchpad=scratchpad,
                steps=steps,
            )

        action = _normalize_action(decision.action)
        if action in {"", "none"}:
            break

        observation: str
        if action == "tavily_search":
            try:
                observation = tavilySearch(decision.action_input)
            except Exception as exc:
                log.warning("Tavily search failed for query=%r: %s", decision.action_input, exc)
                observation = f"Tool error: {exc}"
        else:
            observation = f"Unknown tool: {decision.action or action}"

        step = AgentStep(
            thought=decision.thought,
            action=action,
            action_input=decision.action_input,
            observation=observation,
        )
        steps.append(step)

        scratchpad += (
            f"Thought: {step.thought}\n"
            f"Action: {step.action}\n"
            f"Action Input: {step.action_input}\n"
            f"Observation: {step.observation}\n"
        )

    final_text = _chat(_build_final_messages(input_text, scratchpad))
    if not final_text:
        raise ValueError("Empty final answer from K2 Think agent")

    decision = _parse_agent_response(final_text)
    final_answer = decision.final_answer or final_text.strip()
    return AgentRunResult(final_answer=final_answer, scratchpad=scratchpad, steps=steps)


def runAgent(input_text: str, *, max_iterations: int = 5) -> AgentRunResult:
    return run_agent(input_text, max_iterations=max_iterations)
