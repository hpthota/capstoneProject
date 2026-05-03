"""Phase 6 — memory TTL, allowlist, planner parse/fallback (no live APIs)."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from walle import logging_jsonl
from walle.agent import Agent
from src.tests.react_test_utils import FakeAgentExecutor, StubPlannerCompleter
from walle.persistent_memory import (
    MemorySlice,
    PersistentMemoryStore,
    infer_topic_coarse,
    last_case_id_from_chat,
    merge_memory_slice,
    memory_ttl_hours,
    user_turns_text_blob,
    with_tool_outcomes,
)
from walle.planner import PlanResult, parse_plan_json, plan_summary_for_log, run_planner


class TestMemoryAllowlist(unittest.TestCase):
    def test_merge_prefers_conversation_order_id(self):
        conv = [{"role": "user", "content": "ORD_0000001"}]
        persisted = MemorySlice(last_order_id="ORD_0000002")
        m = merge_memory_slice(user_text="track it", conversation=conv, persisted=persisted)
        self.assertEqual(m.last_order_id, "ORD_0000001")

    def test_with_tool_outcomes_sets_case(self):
        base = MemorySlice(last_order_id="ORD_0000001")
        out = with_tool_outcomes(base, support_case_id="CASE-ABC", return_id_created=None)
        self.assertEqual(out.last_case_id, "CASE-ABC")

    def test_invalid_case_not_stored(self):
        base = MemorySlice()
        out = with_tool_outcomes(base, support_case_id="not-a-case", return_id_created="RET-OK")
        self.assertIsNone(out.last_case_id)
        self.assertEqual(out.last_return_id, "RET-OK")

    def test_infer_topic_unknown_on_email(self):
        self.assertEqual(infer_topic_coarse("reach me at a@b.co"), "unknown")

    def test_last_case_id_from_assistant_message(self):
        conv = [
            {
                "role": "assistant",
                "content": "Ticket opened. Your case ID is CASE-CBC5A3CDB690 for follow-up.",
            }
        ]
        self.assertEqual(last_case_id_from_chat("What is my case ID?", conv), "CASE-CBC5A3CDB690")

    def test_merge_memory_includes_case_from_assistant_when_not_persisted(self):
        conv = [
            {"role": "user", "content": "Cancel ORD_0000791"},
            {
                "role": "assistant",
                "content": "Submitted. Case ID is CASE-XYZ123 for a human agent.",
            },
        ]
        m = merge_memory_slice(user_text="show me my case id", conversation=conv, persisted=None)
        self.assertEqual(m.last_case_id, "CASE-XYZ123")
        self.assertEqual(m.last_order_id, "ORD_0000791")

    def test_tc01_merge_carries_order_id_across_turns_without_new_ord_in_current(self):
        """TC-01: last ORD_* from prior user lines is merged when current turn has no new id."""
        conv = [
            {"role": "user", "content": "Check my order status"},
            {"role": "user", "content": "It is order ORD_0000123"},
        ]
        m = merge_memory_slice(user_text="What is the delivery date?", conversation=conv, persisted=None)
        self.assertEqual(m.last_order_id, "ORD_0000123")

    def test_tc06_later_user_order_id_overrides_persisted(self):
        """TC-06 (allowlisted): newer ORD_* in conversation beats persisted snapshot."""
        conv = [
            {"role": "user", "content": "ORD_0000001"},
            {"role": "user", "content": "Actually use ORD_0000999"},
        ]
        persisted = MemorySlice(last_order_id="ORD_0000001")
        m = merge_memory_slice(user_text="status?", conversation=conv, persisted=persisted)
        self.assertEqual(m.last_order_id, "ORD_0000999")

    def test_tc08_last_order_id_in_user_chronology_wins(self):
        """TC-08 (limited): multiple ORD_* in user messages — last chronological user ORD_* wins."""
        conv = [
            {"role": "user", "content": "Check order ORD_0000111"},
            {"role": "user", "content": "Also ORD_0000222"},
        ]
        m = merge_memory_slice(user_text="What about the second one?", conversation=conv, persisted=None)
        self.assertEqual(m.last_order_id, "ORD_0000222")

    def test_merge_topic_uses_all_user_lines_so_return_beats_bare_ord(self):
        """Return wording in prior user turns must not collapse to order_status on ORD-only follow-up."""
        conv = [{"role": "user", "content": "Tell me about my return"}]
        m = merge_memory_slice(user_text="ORD_0000011", conversation=conv, persisted=None)
        self.assertEqual(m.topic_coarse, "return_refund")

    def test_merge_topic_sticky_return_refund_for_bare_ord_with_persisted(self):
        """If chat history was lost but persisted topic is return, a bare ORD line stays return_refund."""
        persisted = MemorySlice(topic_coarse="return_refund")
        m = merge_memory_slice(user_text="ORD_0000011", conversation=[], persisted=persisted)
        self.assertEqual(m.topic_coarse, "return_refund")

    def test_user_turns_text_blob_order(self):
        conv = [{"role": "user", "content": "first"}, {"role": "assistant", "content": "ok"}]
        blob = user_turns_text_blob("second", conv)
        self.assertEqual(blob, "first\nsecond")


class TestPersistentStore(unittest.TestCase):
    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.path = Path(self._td.name) / "sessions.json"

    def test_roundtrip_upsert_load(self):
        os.environ["WALLE_MEMORY_STORE_PATH"] = str(self.path)
        self.addCleanup(lambda: os.environ.pop("WALLE_MEMORY_STORE_PATH", None))
        store = PersistentMemoryStore()
        sid = "test-session-1"
        store.upsert(sid, MemorySlice(last_order_id="ORD_0000003", topic_coarse="order_status"))
        loaded = store.load(sid)
        self.assertIsNotNone(loaded)
        assert loaded is not None
        self.assertEqual(loaded.last_order_id, "ORD_0000003")

    def test_delete_removes_session(self):
        os.environ["WALLE_MEMORY_STORE_PATH"] = str(self.path)
        self.addCleanup(lambda: os.environ.pop("WALLE_MEMORY_STORE_PATH", None))
        store = PersistentMemoryStore()
        sid = "to-delete"
        store.upsert(sid, MemorySlice(last_order_id="ORD_0000001"))
        store.delete(sid)
        self.assertIsNone(store.load(sid))

    def test_ttl_prunes_stale(self):
        os.environ["WALLE_MEMORY_STORE_PATH"] = str(self.path)
        os.environ["WALLE_MEMORY_TTL_HOURS"] = "24"
        self.addCleanup(lambda: os.environ.pop("WALLE_MEMORY_STORE_PATH", None))
        self.addCleanup(lambda: os.environ.pop("WALLE_MEMORY_TTL_HOURS", None))
        old_ts = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()
        payload = {
            "sessions": {
                "stale": {"updated_at": old_ts, "last_order_id": "ORD_0000001"},
                "fresh": {
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                    "last_order_id": "ORD_0000002",
                },
            }
        }
        self.path.write_text(json.dumps(payload), encoding="utf-8")
        store = PersistentMemoryStore()
        self.assertIsNone(store.load("stale"))
        fr = store.load("fresh")
        self.assertIsNotNone(fr)
        assert fr is not None
        self.assertEqual(fr.last_order_id, "ORD_0000002")


class TestPlanner(unittest.TestCase):
    def test_parse_valid_json(self):
        raw = '{"subgoals": ["Verify order"], "info_needed": [], "suggested_tools": ["get_order"], "notes": "ok"}'
        p = parse_plan_json(raw)
        self.assertIsNotNone(p)
        assert p is not None
        self.assertTrue(p.raw_ok)
        self.assertEqual(p.suggested_tools, ("get_order",))

    def test_parse_fenced_json(self):
        raw = 'Here:\n```json\n{"subgoals": ["a"], "info_needed": [], "suggested_tools": [], "notes": "n"}\n```'
        p = parse_plan_json(raw)
        self.assertIsNotNone(p)
        assert p is not None
        self.assertTrue(p.raw_ok)

    def test_run_planner_fallback_on_exception(self):
        class _Boom:
            def complete(self, *, messages, model=None, temperature=0.0):
                raise RuntimeError("no network")

        p = run_planner(
            user_text="hi",
            memory_block="",
            chat_tail="",
            completer=_Boom(),
        )
        self.assertFalse(p.raw_ok)

    def test_plan_block_non_empty(self):
        p = PlanResult(
            subgoals=("One",),
            info_needed=(),
            suggested_tools=(),
            notes="",
            raw_ok=True,
        )
        self.assertIn("Subgoals", p.to_plan_block())

    def test_parse_plan_json_empty_returns_none(self):
        self.assertIsNone(parse_plan_json(""))
        self.assertIsNone(parse_plan_json("   "))

    def test_parse_plan_json_malformed_returns_none(self):
        self.assertIsNone(parse_plan_json("not json {{{"))
        self.assertIsNone(parse_plan_json("[1, 2, 3]"))

    def test_parse_plan_json_all_empty_lists_ok(self):
        # Note: ``{}`` alone is a valid JSON object but ``parse_plan_json`` treats empty dict as "no plan".
        raw = '{"subgoals": [], "info_needed": [], "suggested_tools": [], "notes": ""}'
        p = parse_plan_json(raw)
        self.assertIsNotNone(p)
        assert p is not None
        self.assertTrue(p.raw_ok)
        self.assertEqual(p.subgoals, ())

    def test_run_planner_invalid_json_returns_fallback(self):
        class _Bad:
            def complete(self, *, messages, model=None, temperature=0.0):
                return "```json\n{broken\n```"

        p = run_planner(
            user_text="hello",
            memory_block="",
            chat_tail="",
            completer=_Bad(),
        )
        self.assertFalse(p.raw_ok)
        self.assertIn("Planner unavailable", p.notes)

    def test_plan_summary_for_log_fallback_shape(self):
        p = PlanResult((), (), (), "x", raw_ok=False)
        self.assertIn("ok=False", plan_summary_for_log(p))


class TestMemoryTtlEnv(unittest.TestCase):
    def tearDown(self) -> None:
        os.environ.pop("WALLE_MEMORY_TTL_HOURS", None)

    def test_clamped(self):
        os.environ["WALLE_MEMORY_TTL_HOURS"] = "999999"
        self.assertEqual(memory_ttl_hours(), 8760.0)


class TestAgentClearMemory(unittest.TestCase):
    def test_clear_session_memory_deletes_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "s.json"
            store = PersistentMemoryStore(path=p)
            agent = Agent(
                strategy_id="minimal",
                enable_logging=False,
                memory_store=store,
                react_executor=FakeAgentExecutor(),
                planner_completer=StubPlannerCompleter(),
            )
            store.upsert("sid-xyz", MemorySlice(last_order_id="ORD_0000001"))
            self.assertIsNotNone(store.load("sid-xyz"))
            agent.clear_session_memory("sid-xyz")
            self.assertIsNone(store.load("sid-xyz"))


class TestLoggingPhase6(unittest.TestCase):
    def test_build_log_record_phase6_fields(self):
        rec = logging_jsonl.build_log_record(
            intent_id="REACT_RESPONSE",
            template_key="safety_first",
            user_text="ORD_0000001 status",
            refusal=False,
            escalation=False,
            strategy_id="safety_first",
            llm_called=True,
            use_react_tools=True,
            session_id="550e8400-e29b-41d4-a716-446655440000",
            planner_ok=True,
            plan_summary="goals=2|need=0|tools=1|ok=True",
            memory_keys_present={"has_order_id": True, "has_case_id": False, "has_return_id": False, "has_topic": True},
        )
        self.assertEqual(rec["session_id"], "550e8400-e29b-41d4-a716-446655440000")
        self.assertTrue(rec["planner_ok"])
        self.assertIn("plan_summary", rec)
