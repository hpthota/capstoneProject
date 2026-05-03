"""Phase 8 — deployment readiness tests (logging + graceful failures)."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from langchain_core.agents import AgentAction

from walle.agent import Agent
from walle.logging_jsonl import build_log_record
from walle.retrieval import RetrievalBundle
from walle.templates import TEMPLATES
from walle.wm_api_client import WmApiClient


class _StubRetriever:
    def retrieve(self, query: str, *, k: int = 4, score_threshold: float | None = 0.22) -> RetrievalBundle:
        return RetrievalBundle(
            context_block="## Retrieval status\n- Status: ok\n",
            sources=("policy.md",),
            top_score=0.77,
            status="ok",
        )


class _FakeExecutor:
    def __init__(self, response: dict[str, object]) -> None:
        self._response = response

    def invoke(self, payload: dict[str, str], config=None) -> dict[str, object]:
        return dict(self._response)


class _RaisingExecutor:
    def invoke(self, payload: dict[str, str], config=None) -> dict[str, object]:
        raise RuntimeError("executor boom")


class _FakeHttpResponse:
    def __init__(self, *, status_code: int, body: object, reason_phrase: str = "ERR") -> None:
        self.status_code = status_code
        self._body = body
        self.reason_phrase = reason_phrase

    def json(self) -> object:
        return self._body


class _FakeHttpClient:
    def __init__(self, response: _FakeHttpResponse) -> None:
        self._response = response

    def get(self, url: str, params: dict[str, object] | None = None) -> _FakeHttpResponse:
        return self._response

    def post(self, url: str, json: dict[str, object]) -> _FakeHttpResponse:
        return self._response

    def close(self) -> None:
        return None


class TestPhase8LogSchema(unittest.TestCase):
    def test_build_log_record_supports_phase8_error_fields(self) -> None:
        rec = build_log_record(
            intent_id="X",
            template_key="X",
            user_text="hello",
            refusal=False,
            escalation=False,
            llm_called=True,
            error_stage="react",
            error_kind="iteration_or_time_limit",
            wm_api_status_code=503,
        )
        self.assertEqual(rec["error_stage"], "react")
        self.assertEqual(rec["error_kind"], "iteration_or_time_limit")
        self.assertEqual(rec["wm_api_status_code"], 503)


class TestPhase8AgentLogging(unittest.TestCase):
    def test_logs_wm_api_status_code_from_tool_observation(self) -> None:
        steps = [
            (
                AgentAction(tool="get_order", tool_input="ORD_0000001", log=""),
                json.dumps({"ok": False, "error": "upstream", "status_code": 503}),
            )
        ]
        fake = _FakeExecutor({"output": "Service degraded.", "intermediate_steps": steps})

        with tempfile.TemporaryDirectory() as td:
            log_path = Path(td) / "phase8.jsonl"
            agent = Agent(
                enable_logging=True,
                log_path=log_path,
                retriever=_StubRetriever(),
                react_executor=fake,
            )
            _ = agent.run_turn("check ORD_0000001 status", conversation=[], session_id="s8")
            rows = [json.loads(x) for x in log_path.read_text(encoding="utf-8").splitlines() if x.strip()]
            self.assertEqual(len(rows), 1)
            row = rows[0]
            self.assertEqual(row.get("wm_api_status_code"), 503)
            self.assertEqual(row.get("error_stage"), "tool_http")
            self.assertEqual(row.get("error_kind"), "wm_api_http_error")

    def test_runtime_exception_returns_llm_error_template(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            log_path = Path(td) / "phase8_runtime.jsonl"
            agent = Agent(
                enable_logging=True,
                log_path=log_path,
                retriever=_StubRetriever(),
                react_executor=_RaisingExecutor(),
            )
            result = agent.run_turn("hello", conversation=[], session_id="s8")
            self.assertEqual(result.response, TEMPLATES["LLM_ERROR"])
            self.assertEqual(result.error_stage, "react")
            self.assertEqual(result.error_kind, "runtime_error")
            row = json.loads(log_path.read_text(encoding="utf-8").splitlines()[-1])
            self.assertEqual(row.get("error_stage"), "react")
            self.assertEqual(row.get("error_kind"), "runtime_error")


class TestPhase8WmApiFailureEnvelope(unittest.TestCase):
    def test_http_error_payload_includes_error_kind_and_status(self) -> None:
        client = WmApiClient(base_url="http://example.test")
        client._client = _FakeHttpClient(  # type: ignore[assignment]
            _FakeHttpResponse(status_code=404, body={"detail": "Order not found"})
        )
        payload = json.loads(client.get_json("/api/oms/orders/ORD_X"))
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["status_code"], 404)
        self.assertEqual(payload["error_kind"], "http_error")

    def test_non_json_response_maps_to_non_json_error_kind(self) -> None:
        class _NonJsonResponse:
            status_code = 502
            reason_phrase = "BAD_GATEWAY"

            def json(self) -> object:
                raise json.JSONDecodeError("bad", "x", 0)

        class _NonJsonClient:
            def get(self, url: str, params: dict[str, object] | None = None) -> _NonJsonResponse:
                return _NonJsonResponse()

            def post(self, url: str, json: dict[str, object]) -> _NonJsonResponse:
                return _NonJsonResponse()

            def close(self) -> None:
                return None

        client = WmApiClient(base_url="http://example.test")
        client._client = _NonJsonClient()  # type: ignore[assignment]
        payload = json.loads(client.get_json("/x"))
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["status_code"], 502)
        self.assertEqual(payload["error_kind"], "non_json_response")

    def test_connect_error_maps_unreachable_envelope(self) -> None:
        class _ConnFailClient:
            def get(self, url: str, params: dict[str, object] | None = None) -> object:
                raise httpx.ConnectError("connection refused")

            def post(self, url: str, json: dict[str, object]) -> object:
                raise httpx.ConnectError("connection refused")

            def close(self) -> None:
                return None

        client = WmApiClient(base_url="http://127.0.0.1:59998")
        client._client = _ConnFailClient()  # type: ignore[assignment]
        payload = json.loads(client.get_json("/api/oms/orders/ORD_1"))
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error_kind"], "unreachable")
        self.assertIn("ConnectError", payload["error"])


class TestPhase8AgentTransportHandling(unittest.TestCase):
    def test_unreachable_tool_observation_overrides_iteration_limit_reply(self) -> None:
        bad_obs = json.dumps(
            {"ok": False, "error": "wm_api unreachable: ConnectError", "error_kind": "unreachable"}
        )
        steps = [(AgentAction(tool="get_order", tool_input="ORD_1", log=""), bad_obs)]
        fake = _FakeExecutor(
            {
                "output": "Agent stopped due to iteration limit or time limit.",
                "intermediate_steps": steps,
            }
        )
        agent = Agent(
            enable_logging=False,
            retriever=_StubRetriever(),
            react_executor=fake,
        )
        with patch.dict(os.environ, {"OPENAI_API_KEY": ""}, clear=False):
            result = agent.run_turn("status?", conversation=[], session_id="st")
        self.assertEqual(result.response, TEMPLATES["WM_API_UNAVAILABLE"])
        self.assertEqual(result.error_stage, "tool_transport")
        self.assertEqual(result.error_kind, "unreachable")


if __name__ == "__main__":
    unittest.main()
