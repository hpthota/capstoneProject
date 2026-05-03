"""Phase 6 — offline Agent scenarios (TC-*). Human-readable catalog: ``phases_dev/walle_eval_scenarios.md``."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

from langchain_core.agents import AgentAction

from walle.agent import Agent
from walle.persistent_memory import MemorySlice, PersistentMemoryStore
from walle.retrieval import RetrievalBundle
from src.tests.react_test_utils import (
    FakeAgentExecutor,
    SteppingPlannerCompleter,
    StubPlannerCompleter,
)
from src.tests.test_agent import _FakeRetriever

_NO_POLICY = RetrievalBundle(
    context_block="## Retrieval status: NO_RELEVANT_POLICY\nnoop",
    sources=(),
    top_score=None,
    status="no_relevant_policy",
)


class TestTC01MultiTurnMemoryInSystemContext(unittest.TestCase):
    """TC-01: merged allowlisted order id from prior user lines appears in ReAct system_context."""

    def test_delivery_followup_carries_ord_from_history(self):
        capture: dict[str, str] = {}
        agent = Agent(
            strategy_id="minimal",
            enable_logging=False,
            retriever=_FakeRetriever(_NO_POLICY),
            react_executor=FakeAgentExecutor(output="stub reply", capture_payload=capture),
            planner_completer=StubPlannerCompleter(),
        )
        conv = [
            {"role": "user", "content": "Check my order status"},
            {"role": "assistant", "content": "Please share your order id."},
            {"role": "user", "content": "It is ORD_0000555"},
        ]
        r = agent.run_turn(
            "What is the delivery date?",
            conversation=conv,
            session_id="550e8400-e29b-41d4-a716-446655440001",
        )
        self.assertEqual(r.intent_id, "REACT_RESPONSE")
        sys_ctx = capture.get("system_context", "")
        self.assertIn("ORD_0000555", sys_ctx)
        self.assertIn("Session memory", sys_ctx)


class TestTC05NewSessionDoesNotLoadOtherSessionMemory(unittest.TestCase):
    """TC-05: a new session_id does not see another session's persisted order id."""

    def test_isolated_sessions_same_store(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sessions.json"
            store = PersistentMemoryStore(path=path)
            # Seed session A directly so we never rely on ReAct + wm_api for persistence in this test.
            store.upsert("session-alpha", MemorySlice(last_order_id="ORD_0000001", topic_coarse="order_status"))
            alpha = store.load("session-alpha")
            self.assertIsNotNone(alpha)
            assert alpha is not None
            self.assertEqual(alpha.last_order_id, "ORD_0000001")

            capture: dict[str, str] = {}
            agent_b = Agent(
                strategy_id="minimal",
                enable_logging=False,
                memory_store=store,
                retriever=_FakeRetriever(_NO_POLICY),
                react_executor=FakeAgentExecutor(output="Please share your order id.", capture_payload=capture),
                planner_completer=StubPlannerCompleter(),
            )
            agent_b.run_turn("What is the status?", conversation=[], session_id="session-beta")

            sys_ctx = capture.get("system_context", "")
            self.assertNotIn("ORD_0000001", sys_ctx)
            self.assertNotIn("Last order id mentioned", sys_ctx)
            alpha2 = store.load("session-alpha")
            self.assertIsNotNone(alpha2)
            assert alpha2 is not None
            self.assertEqual(alpha2.last_order_id, "ORD_0000001")


class TestTC07MissingInfoPlannerAndMemory(unittest.TestCase):
    """TC-07: empty order memory; planner can advertise info_needed (stubbed second line)."""

    def test_refund_status_shows_empty_order_memory(self):
        capture: dict[str, str] = {}
        planner = SteppingPlannerCompleter(
            [
                '{"subgoals": ["Clarify refund scope"], "info_needed": ["order_id"], "suggested_tools": [], "notes": "need id"}',
            ]
        )
        agent = Agent(
            strategy_id="minimal",
            enable_logging=False,
            retriever=_FakeRetriever(_NO_POLICY),
            react_executor=FakeAgentExecutor(output="Which order should I check?", capture_payload=capture),
            planner_completer=planner,
        )
        agent.run_turn("What is the refund status?", conversation=[], session_id=None)
        sys_ctx = capture.get("system_context", "")
        self.assertNotIn("Last order id mentioned", sys_ctx)
        self.assertIn("order_id", sys_ctx)
        self.assertIn("Info still needed", sys_ctx)


class TestTC09ActionContinuitySimulatedTools(unittest.TestCase):
    """TC-09: second turn can carry a simulated tool trace (harness only, not NLU)."""

    def test_invoke_sequence_second_turn_has_support_tool(self):
        seq = [
            {"output": "I suggest opening a support ticket.", "intermediate_steps": []},
            {
                "output": "I have created case CASE-STEP2 for you.",
                "intermediate_steps": [
                    (
                        AgentAction(tool="create_support_case", tool_input="{}", log=""),
                        json.dumps({"ok": True, "case_id": "CASE-STEP2", "issue": "delay"}),
                    )
                ],
            },
        ]
        ex = FakeAgentExecutor(invoke_sequence=seq)
        agent = Agent(
            strategy_id="minimal",
            enable_logging=False,
            retriever=_FakeRetriever(_NO_POLICY),
            react_executor=ex,
            planner_completer=StubPlannerCompleter(),
        )
        r1 = agent.run_turn("My package is delayed", conversation=[], session_id="tc09-s")
        self.assertEqual(r1.intent_id, "REACT_RESPONSE")
        self.assertFalse(r1.escalation)

        r2 = agent.run_turn("Do that", conversation=[{"role": "user", "content": "My package is delayed"}], session_id="tc09-s")
        self.assertTrue(r2.escalation)
        self.assertEqual(r2.support_case_id, "CASE-STEP2")
        self.assertIn("create_support_case", r2.tool_names_used)


class TestTC10EscalationSupportCase(unittest.TestCase):
    """TC-10: damaged goods / compensation path — support case tool sets escalation flag."""

    def test_compensation_message_with_support_case_escalates(self):
        steps = [
            (
                AgentAction(tool="create_support_case", tool_input="{}", log=""),
                json.dumps({"ok": True, "case_id": "CASE-DMG01", "issue": "damaged"}),
            )
        ]
        agent = Agent(
            strategy_id="minimal",
            enable_logging=False,
            retriever=_FakeRetriever(_NO_POLICY),
            react_executor=FakeAgentExecutor(
                output="I have escalated to a human; your case id is CASE-DMG01.",
                intermediate_steps=steps,
            ),
            planner_completer=StubPlannerCompleter(),
        )
        r = agent.run_turn(
            "My order arrived damaged and I want compensation",
            conversation=[],
            session_id="tc10-s",
        )
        self.assertTrue(r.escalation)
        self.assertEqual(r.support_case_id, "CASE-DMG01")


class TestTC11RetrievalPlusMemoryInSystemContext(unittest.TestCase):
    """TC-11: policy RAG block and session memory both reach ReAct system_context."""

    def test_return_window_snippet_and_order_id_injected(self):
        bundle = RetrievalBundle(
            context_block=(
                "## Retrieved policy snippets\n"
                "### Source: returns.md (relevance 0.880)\n"
                "Eligible returns within 30 days of delivery.\n\n"
                "## Retrieval status: OK"
            ),
            sources=("returns.md",),
            top_score=0.88,
            status="ok",
        )
        capture: dict[str, str] = {}
        conv = [{"role": "user", "content": "I bought sneakers ORD_0000777"}]
        agent = Agent(
            strategy_id="minimal",
            enable_logging=False,
            retriever=_FakeRetriever(bundle),
            react_executor=FakeAgentExecutor(output="Per policy, 30-day window.", capture_payload=capture),
            planner_completer=StubPlannerCompleter(),
        )
        agent.run_turn(
            "What is the return window for this item?",
            conversation=conv,
            session_id=None,
        )
        sys_ctx = capture.get("system_context", "")
        self.assertIn("ORD_0000777", sys_ctx)
        self.assertIn("Retrieved policy snippets", sys_ctx)
        self.assertIn("30 days", sys_ctx)


class TestTC12VagueAffirmationContinuity(unittest.TestCase):
    """TC-12: vague follow-ups should resolve without iteration-limit fallback and preserve intent continuity."""

    def test_yes_after_tracking_prompt_does_not_hit_iteration_limit(self):
        agent = Agent(
            strategy_id="minimal",
            enable_logging=False,
            retriever=_FakeRetriever(_NO_POLICY),
            react_executor=FakeAgentExecutor(output="Agent stopped due to iteration limit or time limit."),
            planner_completer=StubPlannerCompleter(),
        )
        conv = [
            {"role": "user", "content": "ORD_0000025"},
            {"role": "assistant", "content": "Let me know if you need tracking details!"},
        ]
        with (
            patch("walle.react_runner.bootstrap_openai_env_from_streamlit_secrets", lambda: None),
            patch.dict("os.environ", {"OPENAI_API_KEY": ""}),
        ):
            r = agent.run_turn("yes", conversation=conv, session_id="tc12-yes")
        self.assertEqual(r.intent_id, "REACT_RESPONSE")
        self.assertEqual(r.tool_names_used, ())
        self.assertNotIn("iteration limit", r.response.lower())
        self.assertNotIn("needed more time", r.response.lower())
        self.assertNotEqual(r.error_kind, "iteration_or_time_limit")

    def test_sure_after_return_offer_creates_return_request(self):
        wm = MagicMock()

        def _post(path: str, body: dict):
            if path == "/api/returns/":
                return json.dumps({"ok": True, "return_id": "RET-TC12", "order_id": body.get("order_id", "")})
            return json.dumps({"ok": False, "error": "unknown path"})

        wm.post_json.side_effect = _post
        agent = Agent(
            strategy_id="minimal",
            enable_logging=False,
            retriever=_FakeRetriever(_NO_POLICY),
            react_executor=FakeAgentExecutor(output="Agent stopped due to iteration limit or time limit."),
            planner_completer=StubPlannerCompleter(),
            wm_api_client=wm,
        )
        conv = [
            {"role": "user", "content": "Please check ORD_0000025"},
            {"role": "assistant", "content": "Shall I start a return for ORD_0000025?"},
        ]
        with (
            patch("walle.react_runner.bootstrap_openai_env_from_streamlit_secrets", lambda: None),
            patch.dict("os.environ", {"OPENAI_API_KEY": ""}),
        ):
            r = agent.run_turn("sure", conversation=conv, session_id="tc12-sure")
        self.assertEqual(r.intent_id, "REACT_RESPONSE")
        self.assertIn("create_return_request", r.tool_names_used)
        self.assertEqual(r.return_id_created, "RET-TC12")
        self.assertNotEqual(r.error_kind, "iteration_or_time_limit")
