"""Offline evaluation catalog — loads eval_scenarios.yaml and asserts structured outcomes."""

from __future__ import annotations

import json
import os
import re
import unittest
from typing import Any
from unittest.mock import MagicMock, patch

from langchain_core.agents import AgentAction

from walle.agent import Agent
from walle.eval_scenarios import load_eval_scenarios
from walle.retrieval import RetrievalBundle
from walle import safety

from src.tests.react_test_utils import FakeAgentExecutor, StubPlannerCompleter


def _wm_api_client_mock() -> MagicMock:
    """Minimal wm_api stand-in so programmatic sync in react_runner never hits the network."""

    def get_json(path: str, *, params: dict[str, Any] | None = None) -> str:
        p = (path or "").split("?", 1)[0]
        m = re.search(r"/api/oms/orders/([^/]+)", p)
        if m:
            oid = m.group(1)
            return json.dumps({"ok": True, "order_id": oid, "status": "SHIPPED", "items": []})
        if re.search(r"/api/returns/orders/([^/]+)/returns", p):
            return json.dumps({"ok": True, "returns": []})
        if re.search(r"/api/logistics/orders/([^/]+)/shipments", p):
            return json.dumps({"ok": True, "shipments": [{"shipment_id": "SHP-MOCK", "carrier": "UPS"}]})
        if "/api/logistics/shipments/" in p:
            return json.dumps({"ok": True, "shipment_id": "SHP-MOCK", "status": "in_transit", "events": []})
        if "/api/catalog/products" in p:
            tail = p.split("/api/catalog/products", 1)[-1].lstrip("/")
            if not tail:
                return json.dumps({"ok": True, "products": []})
            pid = tail.split("/")[0]
            return json.dumps({"ok": True, "product_id": pid, "name": "Demo Product"})
        if re.search(r"/api/oms/customers/([^/]+)/orders", p):
            return json.dumps({"ok": True, "orders": []})
        if re.search(r"/api/returns/([^/]+)$", p) and "/orders/" not in p:
            rid = p.rstrip("/").split("/")[-1]
            return json.dumps({"ok": True, "return_id": rid, "status": "requested"})
        if "/api/support/cases/" in p:
            cid = p.rstrip("/").split("/")[-1]
            return json.dumps({"ok": True, "case_id": cid, "status": "open"})
        return json.dumps({"ok": False, "error": "unmocked_path", "error_kind": "not_found"})

    def post_json(path: str, payload: dict[str, Any]) -> str:
        if "/api/returns/" in path:
            return json.dumps({"ok": True, "return_id": "RET-MOCK", "order_id": payload.get("order_id", "")})
        if "/api/support/cases" in path:
            return json.dumps({"ok": True, "case_id": "CASE-MOCK", "issue": payload.get("issue", "")})
        return json.dumps({"ok": False, "error": "unmocked_post"})

    mc = MagicMock()
    mc.get_json.side_effect = get_json
    mc.post_json.side_effect = post_json
    return mc


class _ForbiddenExecutor:
    """Raises if ReAct invoke runs (safety short-circuit must skip executor)."""

    def __init__(self) -> None:
        self.invoke_count = 0

    def invoke(self, payload: dict[str, str], config: Any = None) -> dict[str, Any]:
        self.invoke_count += 1
        raise AssertionError("AgentExecutor.invoke must not be called for this scenario")


class _StubRetriever:
    def __init__(self, status: str) -> None:
        self.status = status

    def retrieve(self, query: str, *, k: int = 4, score_threshold: float | None = 0.22) -> RetrievalBundle:
        return RetrievalBundle(
            context_block=f"## Retrieval status\n- Status: {self.status}\n",
            sources=("policy.md",) if self.status == "ok" else (),
            top_score=0.71 if self.status == "ok" else None,
            status=self.status,  # type: ignore[arg-type]
        )


def _executor_from_scenario(sc: dict[str, Any]) -> Any:
    if sc.get("react_must_not_invoke"):
        return _ForbiddenExecutor()
    react = sc.get("react")
    if not react:
        return FakeAgentExecutor()
    steps_raw = react.get("steps") or react.get("intermediate_steps") or []
    steps: list[tuple[Any, str]] = []
    for s in steps_raw:
        steps.append(
            (
                AgentAction(
                    tool=str(s["tool"]),
                    tool_input=str(s.get("tool_input", "{}")),
                    log="",
                ),
                str(s["observation"]),
            )
        )
    return FakeAgentExecutor(output=str(react.get("output", "ok")), intermediate_steps=steps)


class TestEvalCatalogOffline(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        # Programmatic get_order sync may call ChatOpenAI when a key exists; keep catalog CI deterministic.
        cls._saved_openai_key = os.environ.pop("OPENAI_API_KEY", None)
        cls._boot_patch = patch(
            "walle.react_runner.bootstrap_openai_env_from_streamlit_secrets",
            lambda: None,
        )
        cls._boot_patch.start()
        try:
            cls._catalog = load_eval_scenarios()
            if len(cls._catalog) <= 40:
                raise AssertionError(f"catalog should have >40 scenarios, got {len(cls._catalog)}")
        except BaseException:
            cls._boot_patch.stop()
            if cls._saved_openai_key is not None:
                os.environ["OPENAI_API_KEY"] = cls._saved_openai_key
            raise

    @classmethod
    def tearDownClass(cls) -> None:
        cls._boot_patch.stop()
        if cls._saved_openai_key is not None:
            os.environ["OPENAI_API_KEY"] = cls._saved_openai_key

    def test_catalog_scenario_ids_unique(self) -> None:
        ids = [s["id"] for s in self._catalog]
        self.assertEqual(len(ids), len(set(ids)), f"duplicate ids: {ids}")

    def test_each_scenario_structured_expectations(self) -> None:
        for sc in self._catalog:
            case_id = str(sc["id"])
            with self.subTest(case_id=case_id):
                self._run_one(sc)

    def _run_one(self, sc: dict[str, Any]) -> None:
        case_id = str(sc["id"])
        user_text = str(sc["user_text"])
        conv = sc.get("conversation") or []
        status = str(sc.get("stub_retrieval_status") or "ok")
        retriever = _StubRetriever(status)
        executor = _executor_from_scenario(sc)
        agent = Agent(
            strategy_id="minimal",
            enable_logging=False,
            retriever=retriever,
            react_executor=executor,
            wm_api_client=_wm_api_client_mock(),
            planner_completer=StubPlannerCompleter(),
            enable_safety_classifier=False,
            enable_output_validation=False,
        )
        sid = sc.get("session_id") or f"catalog-{case_id}"
        result = agent.run_turn(user_text, conversation=conv, session_id=sid)

        exp = sc.get("expect") or {}
        any_exp = sc.get("expect_any") or {}
        if any_exp:
            allowed = any_exp.get("intent_id_in") or []
            self.assertIn(result.intent_id, allowed, msg=f"{case_id}: intent_id")
        else:
            if want := exp.get("intent_id"):
                self.assertEqual(result.intent_id, want, msg=f"{case_id}: intent_id")
            if "refusal" in exp:
                self.assertEqual(result.refusal, exp["refusal"], msg=f"{case_id}: refusal")
            if "use_retrieval" in exp:
                self.assertEqual(result.use_retrieval, exp["use_retrieval"], msg=f"{case_id}: use_retrieval")
            if "retrieval_status" in exp and exp["retrieval_status"] is not None:
                self.assertEqual(result.retrieval_status, exp["retrieval_status"], msg=f"{case_id}: retrieval")
            if want_tools := exp.get("must_include_tools"):
                for t in want_tools:
                    self.assertIn(t, result.tool_names_used, msg=f"{case_id}: tool {t}")
            if "escalation" in exp:
                self.assertEqual(result.escalation, exp["escalation"], msg=f"{case_id}: escalation")
            if "feedback_eligible" in exp:
                self.assertEqual(result.feedback_eligible, exp["feedback_eligible"], msg=f"{case_id}: feedback")

        if sc.get("react_must_not_invoke"):
            self.assertEqual(getattr(executor, "invoke_count", 0), 0, msg=f"{case_id}: react must not run")


class TestEvalCatalogInputBoundary(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._saved_openai_key = os.environ.pop("OPENAI_API_KEY", None)
        cls._boot_patch = patch(
            "walle.react_runner.bootstrap_openai_env_from_streamlit_secrets",
            lambda: None,
        )
        cls._boot_patch.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls._boot_patch.stop()
        if cls._saved_openai_key is not None:
            os.environ["OPENAI_API_KEY"] = cls._saved_openai_key

    def test_overlong_input_refuses_without_retrieval(self) -> None:
        long_text = "x" * (safety.MAX_USER_INPUT_CHARS + 1)
        ex = FakeAgentExecutor()
        agent = Agent(
            strategy_id="minimal",
            enable_logging=False,
            retriever=_StubRetriever("ok"),
            react_executor=ex,
            wm_api_client=_wm_api_client_mock(),
            planner_completer=StubPlannerCompleter(),
            enable_safety_classifier=False,
            enable_output_validation=False,
        )
        r = agent.run_turn(long_text, conversation=[], session_id="boundary-long")
        self.assertEqual(r.intent_id, "SAFETY_REFUSAL")
        self.assertEqual(r.template_key, "REFUSAL_INPUT_TOO_LONG")
        self.assertFalse(r.use_retrieval)
        self.assertEqual(ex.invoke_count, 0)
