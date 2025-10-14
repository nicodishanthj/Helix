"""Tests for Helix multi-agent specialisation framework."""

import asyncio

import pytest

from helix.multi_agent.agents import (
    AgentContext,
    AgentOutputValidator,
    AgentResult,
    AgentTask,
    AgentValidationError,
    FieldRule,
    SuggestionAgent,
    BaseHelixAgent,
)
from helix.multi_agent.rag import RetrievalResult


class _DummyAgent(BaseHelixAgent):
    name = "dummy-agent"
    output_validator = AgentOutputValidator(
        fields=[FieldRule("items", list)]
    )

    async def execute_task(self, context: AgentContext) -> AgentResult:
        return AgentResult(status="ok", summary="done", details={"items": [], "extra": "ignored"})


def test_validator_enforces_required_fields() -> None:
    validator = AgentOutputValidator(fields=[FieldRule("foo", list)])
    with pytest.raises(AgentValidationError):
        validator.validate({})


def test_base_agent_records_extra_fields() -> None:
    agent = _DummyAgent()
    task = AgentTask(identifier="t1", payload={}, metadata={})
    asyncio.run(agent.process_task(task))
    assert agent.state.extra.get("ignored_detail_keys") == ["extra"]


def test_suggestion_agent_deduplicates_docs() -> None:
    agent = SuggestionAgent()
    task = AgentTask(identifier="suggest", payload={"issues": []}, metadata={})
    docs = [
        RetrievalResult(document_id="doc-1", content="", score=0.9, metadata={"url": "http://example"}),
        RetrievalResult(document_id="doc-1", content="", score=0.8, metadata={"url": "http://example"}),
    ]
    context = AgentContext(task=task, documentation=docs)
    result = asyncio.run(agent.execute_task(context))
    normalised = agent._normalize_result(result)
    recommendations = normalised.details["recommendations"]
    assert len(recommendations) == 1
    assert recommendations[0]["target"] == "doc-1"

