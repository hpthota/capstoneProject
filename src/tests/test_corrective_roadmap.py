"""Corrective roadmap — policy in sync summary, preserve ReAct on sync failure, helpers."""

from __future__ import annotations

import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from langchain_core.agents import AgentAction

from walle.react_runner import (
    programmatic_sync_payloads_all_failed,
    run_react_turn,
    _sync_chunk_indicates_reachable_payload,
)


class TestProgrammaticSyncFailurePredicate(unittest.TestCase):
    def test_order_ok_is_success(self) -> None:
        ch = "## Order ORD_1\n" + json.dumps({"ok": True, "order_id": "ORD_1", "status": "SHIPPED"})
        self.assertTrue(_sync_chunk_indicates_reachable_payload(ch))
        self.assertFalse(programmatic_sync_payloads_all_failed([ch]))

    def test_order_unreachable_all_failed(self) -> None:
        ch = "## Order ORD_1\n" + json.dumps(
            {"ok": False, "error": "wm_api unreachable", "error_kind": "unreachable"}
        )
        self.assertFalse(_sync_chunk_indicates_reachable_payload(ch))
        self.assertTrue(programmatic_sync_payloads_all_failed([ch]))

    def test_returns_array_is_success(self) -> None:
        ch = "## Returns for ORD_1\n" + json.dumps([])
        self.assertTrue(_sync_chunk_indicates_reachable_payload(ch))
        self.assertFalse(programmatic_sync_payloads_all_failed([ch]))


class TestSummaryLLMReceivesPolicyContext(unittest.TestCase):
    def test_retrieval_context_in_system_message(self) -> None:
        captured: dict[str, str] = {}

        class _FakePack:
            content = "Summarized reply."

        class _FakeChat:
            def invoke(self, messages, config=None):
                captured["system"] = messages[0].content
                return _FakePack()

        class _SkipReAct:
            tools: list = []

            def invoke(self, payload, config=None):
                return {"output": "", "intermediate_steps": []}

        mc = MagicMock()
        mc.get_json.return_value = json.dumps(
            {"ok": True, "order_id": "ORD_0000999", "status": "NEW", "items": []}
        )

        with (
            patch("walle.react_runner.bootstrap_openai_env_from_streamlit_secrets", lambda: None),
            patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test"}),
            patch("walle.react_runner.ChatOpenAI", return_value=_FakeChat()),
        ):
            out = run_react_turn(
                user_text="ORD_0000999",
                system_context="x" * 100,
                conversation=[],
                executor=_SkipReAct(),
                client=mc,
                retrieval_context_block="## Retrieved policy snippets\n### Source: test.md (relevance 0.9)\n30-day returns.\n\n## Retrieval status: OK",
            )
        self.assertIn("## Retrieved policy snippets", captured["system"])
        self.assertIn("30-day returns", captured["system"])
        self.assertIn("Policy grounding for this reply", captured["system"])
        self.assertEqual(out["output"], "Summarized reply.")


class TestPreserveReactWhenSyncAllFail(unittest.TestCase):
    def test_keeps_prior_react_output(self) -> None:
        class _Exec:
            def invoke(self, payload, config=None):
                return {
                    "output": "From earlier context your order was still processing.",
                    "intermediate_steps": [],
                }

        class _FakePack:
            content = "I could not reach systems sorry."

        class _FakeChat:
            def invoke(self, messages, config=None):
                return _FakePack()

        mc = MagicMock()
        mc.get_json.return_value = json.dumps(
            {"ok": False, "error": "wm_api unreachable", "error_kind": "unreachable"}
        )

        with (
            patch("walle.react_runner.bootstrap_openai_env_from_streamlit_secrets", lambda: None),
            patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test"}),
            patch("walle.react_runner.ChatOpenAI", return_value=_FakeChat()),
        ):
            out = run_react_turn(
                user_text="What about tracking for ORD_0000888?",
                system_context="sys",
                conversation=[],
                executor=_Exec(),
                client=mc,
            )
        self.assertIn("still processing", out["output"])
        self.assertNotIn("I could not reach systems sorry", out["output"])


class TestOpenAIChatClientCachesSdk(unittest.TestCase):
    def test_second_complete_reuses_client(self) -> None:
        from walle.llm_client import OpenAIChatClient

        created: list[object] = []

        class _FakeCompletions:
            def create(self, **kwargs):
                return SimpleNamespace(
                    choices=[SimpleNamespace(message=SimpleNamespace(content="hi"))]
                )

        class _FakeOpenAI:
            def __init__(self, **kwargs):
                created.append(self)
                self.chat = SimpleNamespace(completions=_FakeCompletions())

        client = OpenAIChatClient(api_key="k1", model="gpt-4o-mini")
        with patch("openai.OpenAI", side_effect=_FakeOpenAI):
            client.complete(
                messages=[{"role": "user", "content": "a"}],
                model="gpt-4o-mini",
                temperature=0.0,
            )
            client.complete(
                messages=[{"role": "user", "content": "b"}],
                model="gpt-4o-mini",
                temperature=0.0,
            )
        self.assertEqual(len(created), 1)
