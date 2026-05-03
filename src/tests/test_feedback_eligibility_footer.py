"""Tests for Phase 7 hybrid feedback footer parsing."""

from __future__ import annotations

import unittest

from walle.agent import AgentResult
from langchain_core.agents import AgentAction

from walle.react_runner import (
    normalize_react_customer_reply,
    steps_include_successful_get_order,
    strip_feedback_eligibility_footer,
)


class TestStepsIncludeSuccessfulGetOrder(unittest.TestCase):
    def test_plain_json_observation(self) -> None:
        import json

        payload = json.dumps({"order_id": "ORD_0000788", "status": "SHIPPED"})
        steps = [(AgentAction(tool="get_order", tool_input="ORD_0000788", log=""), payload)]
        self.assertTrue(steps_include_successful_get_order(steps))

    def test_sync_bundle_observation(self) -> None:
        import json

        payload = json.dumps({"order_id": "ORD_0000788", "status": "SHIPPED"})
        obs = f"## Order ORD_0000788\n{payload}"
        steps = [(AgentAction(tool="get_order", tool_input="ORD_0000788", log=""), obs)]
        self.assertTrue(steps_include_successful_get_order(steps))

    def test_ok_false_not_eligible(self) -> None:
        import json

        payload = json.dumps({"ok": False, "error": "timeout"})
        steps = [(AgentAction(tool="get_order", tool_input="ORD_0000788", log=""), payload)]
        self.assertFalse(steps_include_successful_get_order(steps))


class TestStripFeedbackEligibilityFooter(unittest.TestCase):
    def test_no_footer(self) -> None:
        text = "Here is your order status.\nThanks!"
        visible, eligible = strip_feedback_eligibility_footer(text)
        self.assertFalse(eligible)
        self.assertEqual(visible, text.rstrip())

    def test_footer_eligible_true_stripped(self) -> None:
        text = 'Order shipped.\n\nWALLE_FEEDBACK_JSON:{"eligible": true}'
        visible, eligible = strip_feedback_eligibility_footer(text)
        self.assertTrue(eligible)
        self.assertEqual(visible, "Order shipped.")

    def test_footer_only_line(self) -> None:
        text = 'WALLE_FEEDBACK_JSON:{"eligible": true}'
        visible, eligible = strip_feedback_eligibility_footer(text)
        self.assertTrue(eligible)
        self.assertEqual(visible, "")

    def test_footer_eligible_false_not_stripped(self) -> None:
        text = 'Hello\nWALLE_FEEDBACK_JSON:{"eligible": false}'
        visible, eligible = strip_feedback_eligibility_footer(text)
        self.assertFalse(eligible)
        self.assertEqual(visible, text.rstrip())

    def test_malformed_json_not_stripped(self) -> None:
        text = "Hello\nWALLE_FEEDBACK_JSON:{not json"
        visible, eligible = strip_feedback_eligibility_footer(text)
        self.assertFalse(eligible)
        self.assertEqual(visible, text.rstrip())

    def test_wrong_prefix_on_last_line(self) -> None:
        text = "Hello\nOTHER:json"
        visible, eligible = strip_feedback_eligibility_footer(text)
        self.assertFalse(eligible)
        self.assertEqual(visible, text.rstrip())

    def test_multiline_body_preserves_inner_lines(self) -> None:
        text = 'Line1\nLine2\n\nWALLE_FEEDBACK_JSON:{"eligible": true}'
        visible, eligible = strip_feedback_eligibility_footer(text)
        self.assertTrue(eligible)
        self.assertEqual(visible, "Line1\nLine2")

    def test_visible_then_normalize_iteration_limit(self) -> None:
        raw = 'Sorry\nWALLE_FEEDBACK_JSON:{"eligible": true}'
        visible, _ = strip_feedback_eligibility_footer(raw)
        out = normalize_react_customer_reply(visible, limit_template="LIMIT")
        self.assertEqual(out, "Sorry")

    def test_agent_result_feedback_eligible_defaults_false(self) -> None:
        r = AgentResult(
            response="x",
            intent_id="i",
            template_key="t",
            refusal=False,
            escalation=False,
            strategy_id="minimal",
            use_retrieval=False,
            retrieval_status=None,
            retrieval_sources=(),
            retrieval_top_score=None,
        )
        self.assertFalse(r.feedback_eligible)


if __name__ == "__main__":
    unittest.main()
