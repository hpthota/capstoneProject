"""Phase 7 — adaptation rules and global aggregate (no Streamlit)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from walle.adaptation_rules import (
    EffectiveParams,
    FeedbackEvent,
    GlobalAggregate,
    clamp_k,
    clamp_threshold,
    compute_next_params,
    feedback_event_from_dict,
    merge_global_aggregate,
    recommended_defaults_from_global,
)
from walle.feedback_persistence import FeedbackGlobalStore, FeedbackSessionStore


class TestClamp(unittest.TestCase):
    def test_k(self) -> None:
        self.assertEqual(clamp_k(0), 2)  # _K_MIN raised from 1 to 2 (Phase 9: prevent feedback death spiral)
        self.assertEqual(clamp_k(99), 8)

    def test_threshold(self) -> None:
        self.assertEqual(clamp_threshold(-1), 0.0)
        self.assertEqual(clamp_threshold(2), 0.9)


class TestMergeGlobal(unittest.TestCase):
    def test_counts(self) -> None:
        g = GlobalAggregate()
        ev = FeedbackEvent(
            0,
            "down",
            "none",
            "safety_first",
            4,
            0.22,
        )
        g2 = merge_global_aggregate(g, ev)
        self.assertEqual(g2.total_down, 1)
        self.assertEqual(g2.total_up, 0)
        self.assertEqual(g2.per_strategy_down.get("safety_first"), 1)


class TestRecommendedDefaults(unittest.TestCase):
    def test_cold_start(self) -> None:
        d = recommended_defaults_from_global(GlobalAggregate())
        self.assertEqual(d.strategy_id, "safety_first")
        self.assertEqual(d.retriever_k, 4)

    def test_high_down_ratio(self) -> None:
        g = GlobalAggregate(total_up=2, total_down=5)
        d = recommended_defaults_from_global(g)
        self.assertEqual(d.strategy_id, "safety_first")
        self.assertGreaterEqual(d.retrieval_threshold, 0.22)


class TestComputeNextParams(unittest.TestCase):
    def test_thumbs_down_raises_threshold(self) -> None:
        cur = EffectiveParams("structured", 4, 0.22)
        ev = FeedbackEvent(0, "down", "none", "structured", 4, 0.22)
        nxt, expl = compute_next_params(cur, ev, ())
        self.assertGreater(nxt.retrieval_threshold, cur.retrieval_threshold)
        self.assertIn("Thumbs down", expl)

    def test_two_consecutive_downs_decrease_k(self) -> None:
        cur = EffectiveParams("cot_light", 4, 0.3)
        first = FeedbackEvent(0, "down", "none", "cot_light", 4, 0.22)
        ev = FeedbackEvent(1, "down", "none", "cot_light", 4, 0.22)
        nxt1, _ = compute_next_params(cur, first, ())
        nxt2, expl = compute_next_params(nxt1, ev, (first,))
        self.assertLessEqual(nxt2.retriever_k, nxt1.retriever_k)
        self.assertIn("consecutive", expl)

    def test_thumbs_down_moves_toward_safety_first(self) -> None:
        cur = EffectiveParams("cot_light", 4, 0.22)
        ev = FeedbackEvent(0, "down", "none", "cot_light", 4, 0.22)
        nxt, _ = compute_next_params(cur, ev, ())
        self.assertEqual(nxt.strategy_id, "structured")

    def test_minimal_down_becomes_safety_first(self) -> None:
        cur = EffectiveParams("minimal", 4, 0.22)
        ev = FeedbackEvent(0, "down", "none", "minimal", 4, 0.22)
        nxt, expl = compute_next_params(cur, ev, ())
        self.assertEqual(nxt.strategy_id, "safety_first")
        self.assertIn("minimal", expl)

    def test_feedback_event_roundtrip(self) -> None:
        ev = FeedbackEvent(3, "up", "too_verbose", "structured", 5, 0.1)
        d = ev.__dict__
        ev2 = feedback_event_from_dict(d)
        self.assertIsNotNone(ev2)
        assert ev2 is not None
        self.assertEqual(ev2.message_index, 3)
        self.assertEqual(ev2.tag, "too_verbose")

    def test_feedback_event_roundtrip_issue_partially_resolved(self) -> None:
        ev = FeedbackEvent(5, "down", "issue_partially_resolved", "structured", 4, 0.22)
        ev2 = feedback_event_from_dict(ev.__dict__)
        self.assertIsNotNone(ev2)
        assert ev2 is not None
        self.assertEqual(ev2.tag, "issue_partially_resolved")

    def test_feedback_event_roundtrip_need_human_agent(self) -> None:
        ev = FeedbackEvent(6, "down", "need_human_agent", "cot_light", 4, 0.22)
        ev2 = feedback_event_from_dict(ev.__dict__)
        self.assertIsNotNone(ev2)
        assert ev2 is not None
        self.assertEqual(ev2.tag, "need_human_agent")

    def test_issue_partially_resolved_increases_k(self) -> None:
        cur = EffectiveParams("structured", 4, 0.22)
        ev = FeedbackEvent(7, "up", "issue_partially_resolved", "structured", 4, 0.22)
        nxt, expl = compute_next_params(cur, ev, ())
        self.assertGreaterEqual(nxt.retriever_k, 5)
        self.assertIn("issue_partially_resolved", expl)

    def test_need_human_agent_switches_to_safety_first(self) -> None:
        cur = EffectiveParams("cot_light", 4, 0.22)
        ev = FeedbackEvent(8, "down", "need_human_agent", "cot_light", 4, 0.22)
        nxt, expl = compute_next_params(cur, ev, ())
        self.assertEqual(nxt.strategy_id, "safety_first")
        self.assertIn("need_human_agent", expl)


class TestFeedbackPersistence(unittest.TestCase):
    def test_session_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "sess.json"
            store = FeedbackSessionStore(path=p)
            ev = FeedbackEvent(0, "up", "none", "safety_first", 4, 0.22)
            from dataclasses import asdict

            store.append_event("sid-a", asdict(ev))
            loaded = store.load_events("sid-a")
            self.assertEqual(len(loaded), 1)
            self.assertEqual(loaded[0].rating, "up")

    def test_global_store_update_no_deadlock(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "g.json"
            store = FeedbackGlobalStore(path=p)
            ev = FeedbackEvent(0, "down", "none", "cot_light", 4, 0.22)
            g2 = store.update_with_event(ev)
            self.assertEqual(g2.total_down, 1)
            raw = json.loads(p.read_text(encoding="utf-8"))
            self.assertEqual(raw["aggregate"]["total_down"], 1)


if __name__ == "__main__":
    unittest.main()
