"""Phase 5 — wm_api client, tool metadata parsing (no live OpenAI / wm_api)."""

from __future__ import annotations

import json
import os
import unittest
from unittest.mock import MagicMock, patch

from langchain_core.agents import AgentAction

from walle.react_runner import (
    collect_order_ids_from_user_messages,
    extract_order_ids_from_text,
    extract_tool_metadata,
    infer_latest_wm_api_transport_error_kind,
    intermediate_steps_used_tool,
    is_bare_order_id_message,
    return_intent_in_recent_user_messages,
    run_react_turn,
    steps_include_wm_api_transport_failure,
    summarize_intermediate_steps,
)
from walle.wm_api_client import WmApiClient


class TestWmApiClient(unittest.TestCase):
    def test_get_json_success(self):
        client = WmApiClient(base_url="http://example.test")
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"a": 1}
        mock_resp.reason_phrase = "OK"
        mock_http = MagicMock()
        mock_http.get.return_value = mock_resp
        client._client = mock_http  # type: ignore[attr-defined]
        out = client.get_json("/api/oms/orders/ORD-1")
        self.assertIn('"a": 1', out)
        client.close()

    def test_get_json_timeout(self):
        import httpx

        client = WmApiClient(base_url="http://example.test")
        mock_http = MagicMock()
        mock_http.get.side_effect = httpx.TimeoutException("timeout")
        client._client = mock_http  # type: ignore[attr-defined]
        out = client.get_json("/api/oms/orders/x")
        data = json.loads(out)
        self.assertFalse(data.get("ok", True))
        self.assertIn("timed out", data["error"].lower())
        client.close()


class TestWmApiTransportStepSignals(unittest.TestCase):
    def test_detects_unreachable_in_get_order_observation(self) -> None:
        obs = json.dumps({"ok": False, "error": "wm_api unreachable: ConnectError", "error_kind": "unreachable"})
        steps = [(AgentAction(tool="get_order", tool_input="ORD_1", log=""), obs)]
        self.assertTrue(steps_include_wm_api_transport_failure(steps))
        self.assertEqual(infer_latest_wm_api_transport_error_kind(steps), "unreachable")

    def test_wrapped_order_blob(self) -> None:
        obs = "## Order ORD_1\n" + json.dumps(
            {"ok": False, "error": "wm_api unreachable: ConnectError", "error_kind": "unreachable"}
        )
        steps = [(AgentAction(tool="get_order", tool_input="ORD_1", log=""), obs)]
        self.assertTrue(steps_include_wm_api_transport_failure(steps))


class TestBareOrderIdMessage(unittest.TestCase):
    def test_detects_single_id_line_only(self) -> None:
        self.assertTrue(is_bare_order_id_message("ORD_0000872", ("ORD_0000872",)))
        self.assertTrue(is_bare_order_id_message("  ord_0000872  ", ("ORD_0000872",)))
        self.assertFalse(is_bare_order_id_message("Can you help me track my order?", ()))
        self.assertFalse(is_bare_order_id_message("track ORD_0000872", ("ORD_0000872",)))

    def test_bare_order_id_skips_executor_invoke(self) -> None:
        """Regression: lone ORD_* must not enter ReAct (LangChain iteration limit, empty steps)."""

        class _CountExec:
            def __init__(self) -> None:
                self.invocations = 0

            def invoke(self, payload: dict[str, str], config=None) -> dict:
                self.invocations += 1
                return {"output": "unused", "intermediate_steps": []}

        ex = _CountExec()
        mc = MagicMock()
        mc.get_json.return_value = json.dumps(
            {"ok": True, "order_id": "ORD_42", "status": "SHIPPED", "items": []}
        )

        with (
            patch("walle.react_runner.bootstrap_openai_env_from_streamlit_secrets", lambda: None),
            patch.dict(os.environ, {"OPENAI_API_KEY": ""}),
        ):
            out = run_react_turn(
                user_text="ORD_42",
                system_context="x" * 5000,
                conversation=[],
                executor=ex,  # type: ignore[arg-type]
                client=mc,
            )
        self.assertEqual(ex.invocations, 0)
        self.assertIn("get_order", out["tool_names"])
        self.assertIn("ORD_42", out["output"])
        self.assertNotIn("iteration limit", out["output"].lower())


class TestOrderIdScan(unittest.TestCase):
    def test_extract_order_ids_normalizes(self):
        self.assertEqual(extract_order_ids_from_text("check ord_0000304 ok"), ("ORD_0000304",))

    def test_collect_from_conversation(self):
        conv = [{"role": "user", "content": "where is it?"}]
        self.assertEqual(
            collect_order_ids_from_user_messages("ORD_0000304", conv),
            ("ORD_0000304",),
        )

    def test_current_turn_only_for_stale_id(self):
        """Follow-up without ORD_* must not be treated as carrying the old id for forced-get logic."""
        conv = [{"role": "user", "content": "ORD_0000296"}]
        self.assertEqual(extract_order_ids_from_text("cancel it"), ())
        self.assertEqual(
            collect_order_ids_from_user_messages("cancel it", conv),
            ("ORD_0000296",),
        )

    def test_intermediate_steps_used_tool(self):
        steps = [(AgentAction(tool="get_order", tool_input="ORD_1", log=""), "{}")]
        self.assertTrue(intermediate_steps_used_tool(steps, "get_order"))
        self.assertFalse(intermediate_steps_used_tool(steps, "list_order_shipments"))
        self.assertFalse(intermediate_steps_used_tool([], "get_order"))


class TestReturnIntentRouting(unittest.TestCase):
    def test_return_intent_detected_across_turns(self):
        conv = [{"role": "user", "content": "Tell me about my return"}]
        self.assertTrue(return_intent_in_recent_user_messages("ORD_0000011", conv))

    def test_no_return_intent_shipment_only(self):
        conv = [{"role": "user", "content": "Where is my package?"}]
        self.assertFalse(return_intent_in_recent_user_messages("ORD_0000011", conv))

    def test_programmatic_list_returns_and_order_when_return_intent(self):
        """Regression: return question + bare ORD line should fetch returns JSON, not OMS-only."""

        class _NoReAct:
            def invoke(self, payload: dict[str, str], config=None) -> dict:
                return {"output": "ignored", "intermediate_steps": []}

        mc = MagicMock()

        def _gj(path: str, params=None):
            if "/api/returns/orders/" in path:
                return json.dumps(
                    [{"return_id": "RET-TST", "status": "requested", "order_id": "ORD_0000011"}]
                )
            if "/api/oms/orders/" in path:
                return json.dumps({"ok": True, "order_id": "ORD_0000011", "status": "DELIVERED"})
            return "{}"

        mc.get_json.side_effect = _gj

        with (
            patch("walle.react_runner.bootstrap_openai_env_from_streamlit_secrets", lambda: None),
            patch.dict(os.environ, {"OPENAI_API_KEY": ""}),
        ):
            out = run_react_turn(
                user_text="ORD_0000011",
                system_context="sys",
                conversation=[{"role": "user", "content": "Tell me about my return"}],
                executor=_NoReAct(),
                client=mc,
            )
        names = out["tool_names"]
        self.assertIn("list_returns_for_order", names)
        self.assertIn("get_order", names)
        self.assertIn("RET-TST", out["output"])

    def test_programmatic_list_returns_when_topic_coarse_return_refund(self):
        """Bare ORD line with empty conversation still loads returns if topic_coarse is return_refund."""

        class _NoReAct:
            def invoke(self, payload: dict[str, str], config=None) -> dict:
                return {"output": "ignored", "intermediate_steps": []}

        mc = MagicMock()

        def _gj(path: str, params=None):
            if "/api/returns/orders/" in path:
                return json.dumps(
                    [{"return_id": "RET-TST", "status": "requested", "order_id": "ORD_0000011"}]
                )
            if "/api/oms/orders/" in path:
                return json.dumps({"ok": True, "order_id": "ORD_0000011", "status": "DELIVERED"})
            return "{}"

        mc.get_json.side_effect = _gj

        with (
            patch("walle.react_runner.bootstrap_openai_env_from_streamlit_secrets", lambda: None),
            patch.dict(os.environ, {"OPENAI_API_KEY": ""}),
        ):
            out = run_react_turn(
                user_text="ORD_0000011",
                system_context="sys",
                conversation=[],
                executor=_NoReAct(),
                client=mc,
                topic_coarse="return_refund",
            )
        self.assertIn("list_returns_for_order", out["tool_names"])
        self.assertIn("RET-TST", out["output"])

    def test_programmatic_returns_use_conv_order_id_when_current_line_omits_ord(self):
        """Return affirmations without ORD_* on the line still sync tools using prior user ORD (log H2/H3)."""

        class _NoReAct:
            def invoke(self, payload: dict[str, str], config=None) -> dict:
                return {
                    "output": "Agent stopped due to iteration limit or time limit.",
                    "intermediate_steps": [],
                }

        mc = MagicMock()

        def _gj(path: str, params=None):
            if "/api/returns/orders/" in path:
                return json.dumps(
                    [{"return_id": "RET-TST", "status": "requested", "order_id": "ORD_0000018"}]
                )
            if "/api/oms/orders/" in path:
                return json.dumps(
                    {"ok": True, "order_id": "ORD_0000018", "status": "DELIVERED", "items": []}
                )
            return "{}"

        mc.get_json.side_effect = _gj

        with (
            patch("walle.react_runner.bootstrap_openai_env_from_streamlit_secrets", lambda: None),
            patch.dict(os.environ, {"OPENAI_API_KEY": ""}),
        ):
            out = run_react_turn(
                user_text="yes i want to return it",
                system_context="sys",
                conversation=[
                    {
                        "role": "user",
                        "content": (
                            "Tell me if item PROD_001225 is eligible for return for my order ORD_0000018"
                        ),
                    },
                ],
                executor=_NoReAct(),
                client=mc,
                topic_coarse="return_refund",
            )
        self.assertIn("list_returns_for_order", out["tool_names"])
        self.assertIn("get_order", out["tool_names"])
        self.assertNotIn("iteration limit", out["output"].lower())


class TestReactMetadata(unittest.TestCase):
    def test_extract_support_and_return_ids(self):
        steps = [
            (
                AgentAction(tool="get_order", tool_input="{}", log=""),
                json.dumps({"order_id": "O1", "status": "SHIPPED"}),
            ),
            (
                AgentAction(tool="create_support_case", tool_input="{}", log=""),
                json.dumps({"case_id": "CASE-ABC123", "issue": "refund"}),
            ),
            (
                AgentAction(tool="create_return_request", tool_input="{}", log=""),
                json.dumps({"return_id": "RET-XYZ", "order_id": "O1"}),
            ),
        ]
        names, case_id, ret_id = extract_tool_metadata(steps)
        self.assertEqual(names, ("get_order", "create_support_case", "create_return_request"))
        self.assertEqual(case_id, "CASE-ABC123")
        self.assertEqual(ret_id, "RET-XYZ")

    def test_summarize_steps_truncates(self):
        steps = [
            (AgentAction(tool="get_order", tool_input="{}", log=""), "x" * 2000),
        ]
        s = summarize_intermediate_steps(steps, max_chars=100)
        self.assertLessEqual(len(s), 100)


if __name__ == "__main__":
    unittest.main()
