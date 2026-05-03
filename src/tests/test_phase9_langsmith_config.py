"""Phase 9 — LangSmith wiring and trace config (offline; no LangSmith network)."""

from __future__ import annotations

import unittest

from walle.agent import Agent
from walle.react_runner import build_react_trace_config, run_react_turn
from walle.retrieval import RetrievalBundle

from src.tests.react_test_utils import FakeAgentExecutor, StubPlannerCompleter
from src.tests.test_agent import _FakeRetriever


class TestBuildReactTraceConfig(unittest.TestCase):
    def test_includes_tags_and_populated_metadata(self) -> None:
        cfg = build_react_trace_config(
            strategy_id="safety_first",
            session_id="sess-1",
            retrieval_status="ok",
            topic_coarse="order_status",
        )
        self.assertEqual(cfg["tags"], ["walle", "react_turn"])
        self.assertEqual(
            cfg["metadata"],
            {
                "strategy_id": "safety_first",
                "session_id": "sess-1",
                "retrieval_status": "ok",
                "topic_coarse": "order_status",
            },
        )

    def test_omits_empty_optional_fields(self) -> None:
        cfg = build_react_trace_config()
        self.assertEqual(cfg["tags"], ["walle", "react_turn"])
        self.assertEqual(cfg["metadata"], {})


class TestAgentPassesTraceConfigToExecutor(unittest.TestCase):
    def test_fake_executor_receives_langsmith_runnable_config(self) -> None:
        bundle = RetrievalBundle(
            context_block="## Retrieval status: NO_RELEVANT_POLICY\nnoop",
            sources=(),
            top_score=None,
            status="no_relevant_policy",
        )
        ex = FakeAgentExecutor(output="ok")
        agent = Agent(
            strategy_id="minimal",
            enable_logging=False,
            retriever=_FakeRetriever(bundle),
            react_executor=ex,
            planner_completer=StubPlannerCompleter(),
        )
        agent.run_turn("hello", session_id="session-abc-123")
        cfg = ex.last_invoke_config
        self.assertIsNotNone(cfg)
        assert isinstance(cfg, dict)
        self.assertIn("walle", cfg.get("tags", []))
        meta = cfg.get("metadata") or {}
        self.assertEqual(meta.get("strategy_id"), "minimal")
        self.assertEqual(meta.get("session_id"), "session-abc-123")
        self.assertEqual(meta.get("retrieval_status"), "no_relevant_policy")


class _EchoExec:
    def __init__(self) -> None:
        self.last_config: object | None = None

    def invoke(self, payload: dict[str, str], config=None) -> dict:
        self.last_config = config
        return {"output": "echo", "intermediate_steps": []}


class TestRunReactTurnWithStubExecutor(unittest.TestCase):
    """Ensures run_react_turn still works with test doubles (tracing decorator + config kw)."""

    def test_invoke_receives_config(self) -> None:
        ex = _EchoExec()
        out = run_react_turn(
            user_text="hi",
            system_context="sys",
            conversation=[],
            executor=ex,  # type: ignore[arg-type]
            strategy_id="minimal",
            session_id="s1",
            retrieval_status="ok",
        )
        self.assertEqual(out["output"], "echo")
        self.assertIsInstance(ex.last_config, dict)
        meta = (ex.last_config or {}).get("metadata") or {}
        self.assertEqual(meta.get("strategy_id"), "minimal")
        self.assertEqual(meta.get("session_id"), "s1")
