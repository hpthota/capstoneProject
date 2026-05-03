"""LangChain ReAct agent + AgentExecutor (Phase 5). Pipeline map: ``README.md`` in this package."""

from __future__ import annotations

import json
import os
import re
from typing import Any

from langchain.agents import AgentExecutor, create_react_agent
from langchain_core.agents import AgentAction
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langsmith import traceable

from .local_secrets import bootstrap_openai_env_from_streamlit_secrets
from .prompts import POLICY_GROUNDING_RULES
from .react_template import (
    build_react_prompt_template,
    format_chat_history,
    format_chat_history_for_planner,
)
from .tools.wm_tools import build_wm_api_tools
from .wm_api_client import WmApiClient


def _escape_braces_for_prompt_template(text: str) -> str:
    """PromptTemplate uses str.format; policy snippets may contain ``{``/``}``."""
    return text.replace("{", "{{").replace("}", "}}")


_ORDER_ID_RE = re.compile(r"\b(ORD_[0-9]+)\b", re.IGNORECASE)
# Prior + current user text: customer asking about returns / RMA / eligibility (not generic "refund" alone).
_RETURN_INTENT_RE = re.compile(
    r"\b(returns?|rma|exchange|eligible|return\s+window|return\s+status|my\s+return|about\s+my\s+return)\b",
    re.IGNORECASE,
)


def return_intent_in_recent_user_messages(
    user_text: str,
    conversation: list[dict[str, str]] | None,
) -> bool:
    """True if recent **user** lines (including current) look like a return / RMA question."""
    parts: list[str] = []
    if conversation:
        for msg in conversation[-12:]:
            if msg.get("role") != "user":
                continue
            c = (msg.get("content") or "").strip()
            if c:
                parts.append(c)
    u = (user_text or "").strip()
    if u:
        parts.append(u)
    blob = "\n".join(parts)
    return bool(_RETURN_INTENT_RE.search(blob))


def extract_order_ids_from_text(text: str) -> tuple[str, ...]:
    """Normalize seeded OMS ids (e.g. ORD_0000304) from free text."""
    seen: dict[str, None] = {}
    for m in _ORDER_ID_RE.finditer(text or ""):
        raw = m.group(1).upper()
        if not raw.startswith("ORD_"):
            continue
        suffix = raw[4:]
        if suffix.isdigit():
            norm = f"ORD_{suffix}"
            seen.setdefault(norm, None)
    return tuple(seen.keys())


def is_bare_order_id_message(user_text: str, order_ids: tuple[str, ...]) -> bool:
    """True when the user line is only a single normalized ORD_* id (common after chip → paste id)."""
    if len(order_ids) != 1:
        return False
    return (user_text or "").strip().upper() == order_ids[0].upper()


def collect_order_ids_from_user_messages(
    user_text: str,
    conversation: list[dict[str, str]] | None,
) -> tuple[str, ...]:
    """Scan current user message and prior **user** turns (tests / diagnostics). Not used for programmatic get_order."""
    parts: list[str] = []
    if conversation:
        for msg in conversation:
            if msg.get("role") != "user":
                continue
            c = (msg.get("content") or "").strip()
            if c:
                parts.append(c)
    u = (user_text or "").strip()
    if u:
        parts.append(u)
    return extract_order_ids_from_text("\n".join(parts))


def intermediate_steps_used_tool(steps: list[tuple[Any, str]] | None, tool_name: str) -> bool:
    for action, _ in steps or []:
        if getattr(action, "tool", "") == tool_name:
            return True
    return False


def is_react_iteration_or_time_limit_message(text: str) -> bool:
    t = (text or "").lower()
    return "agent stopped due to iteration limit" in t or "iteration limit or time limit" in t


def normalize_react_customer_reply(text: str, *, limit_template: str) -> str:
    """Replace LangChain forced-stop wording with a customer-safe template."""
    if is_react_iteration_or_time_limit_message(text):
        return limit_template.strip()
    return (text or "").strip()


# Phase 7 — hybrid feedback gating: model may append this exact prefix + JSON on the final line only.
_FEEDBACK_FOOTER_PREFIX = "WALLE_FEEDBACK_JSON:"


def strip_feedback_eligibility_footer(text: str) -> tuple[str, bool]:
    """
    If the last non-empty line is ``WALLE_FEEDBACK_JSON:{...}`` with valid JSON and
    ``"eligible": true``, remove that line and return (visible_text, True).

    Any other shape (missing line, malformed JSON, eligible not true) returns
    (original stripped text, False) without mutating body lines.
    """
    raw = (text or "").rstrip()
    if not raw:
        return "", False
    lines = raw.split("\n")
    last = lines[-1].strip()
    if not last.startswith(_FEEDBACK_FOOTER_PREFIX):
        return raw, False
    payload = last[len(_FEEDBACK_FOOTER_PREFIX) :].strip()
    try:
        obj = json.loads(payload)
    except (json.JSONDecodeError, TypeError):
        return raw, False
    if not isinstance(obj, dict):
        return raw, False
    if obj.get("eligible") is not True:
        return raw, False
    body_lines = lines[:-1]
    while body_lines and not body_lines[-1].strip():
        body_lines.pop()
    visible = "\n".join(body_lines).rstrip()
    return visible, True


def _parse_tool_observation(obs: str) -> dict[str, Any] | None:
    try:
        data = json.loads(obs)
    except (json.JSONDecodeError, TypeError):
        return None
    return data if isinstance(data, dict) else None


_WM_API_TRANSPORT_ERROR_KINDS = frozenset({"unreachable", "timeout"})


def _observation_error_dict(blob: str) -> dict[str, Any] | None:
    """Parse wm_api-style error JSON from a tool observation (plain or ``## Order …`` wrapped)."""
    raw = blob if isinstance(blob, str) else str(blob)
    parsed = _parse_tool_observation(raw)
    if parsed is None and "## Order" in raw:
        tail = raw.split("\n", 1)[-1] if "\n" in raw else raw
        parsed = _parse_tool_observation(tail)
    if not isinstance(parsed, dict) or parsed.get("ok") is not False:
        return None
    return parsed


def steps_include_wm_api_transport_failure(steps: list[tuple[Any, str]] | None) -> bool:
    """True if any tool step returned ``ok: false`` with ``error_kind`` timeout or unreachable."""
    for _, obs in steps or []:
        blob = obs if isinstance(obs, str) else str(obs)
        data = _observation_error_dict(blob)
        if data is None:
            continue
        ek = data.get("error_kind")
        if isinstance(ek, str) and ek in _WM_API_TRANSPORT_ERROR_KINDS:
            return True
    return False


def infer_latest_wm_api_transport_error_kind(steps: list[tuple[Any, str]] | None) -> str | None:
    """Last ``error_kind`` among transport failures in step order (``unreachable`` or ``timeout``)."""
    last: str | None = None
    for _, obs in steps or []:
        blob = obs if isinstance(obs, str) else str(obs)
        data = _observation_error_dict(blob)
        if data is None:
            continue
        ek = data.get("error_kind")
        if isinstance(ek, str) and ek in _WM_API_TRANSPORT_ERROR_KINDS:
            last = ek
    return last


def _extract_status_code_from_blob(blob: str) -> int | None:
    parsed = _parse_tool_observation(blob)
    if isinstance(parsed, dict):
        code = parsed.get("status_code")
        if isinstance(code, int):
            return code
    if "## " in blob and "\n" in blob:
        for part in blob.split("\n\n"):
            body = part.split("\n", 1)[-1] if "\n" in part else part
            parsed_part = _parse_tool_observation(body)
            if isinstance(parsed_part, dict):
                code = parsed_part.get("status_code")
                if isinstance(code, int):
                    return code
    return None


def extract_latest_wm_api_status_code(steps: list[tuple[Any, str]] | None) -> int | None:
    """Return the latest wm_api status_code seen in tool observations, if present."""
    latest: int | None = None
    for _, obs in steps or []:
        blob = obs if isinstance(obs, str) else str(obs)
        code = _extract_status_code_from_blob(blob)
        if code is not None:
            latest = code
    return latest


def summarize_intermediate_steps(steps: list[tuple[Any, str]], *, max_chars: int = 4000) -> str:
    chunks: list[str] = []
    for action, obs in steps:
        tool = getattr(action, "tool", "?")
        o = obs if len(obs) <= 400 else obs[:400] + "…"
        chunks.append(f"- {tool}: {o}")
    text = "\n".join(chunks)
    if len(text) > max_chars:
        return text[:max_chars]
    return text


def _sync_chunk_indicates_reachable_payload(chunk: str) -> bool:
    """True when a programmatic sync chunk looks like a successful tool body (not only ok:false errors)."""
    raw = chunk if isinstance(chunk, str) else str(chunk)
    body = raw.split("\n", 1)[-1].strip() if "\n" in raw else raw.strip()
    if not body:
        return False
    if "## Returns for" in raw:
        try:
            data = json.loads(body)
        except (json.JSONDecodeError, TypeError):
            return False
        if isinstance(data, list):
            return True
        if isinstance(data, dict) and data.get("ok") is not False:
            return True
        return False
    parsed = _parse_tool_observation(body)
    if isinstance(parsed, dict) and parsed.get("ok") is not False and parsed.get("order_id"):
        return True
    return False


def programmatic_sync_payloads_all_failed(sync_chunks: list[str]) -> bool:
    """True when every sync chunk is present but none carries a successful order/returns payload (review Scenario 5)."""
    if not sync_chunks:
        return False
    return not any(_sync_chunk_indicates_reachable_payload(c) for c in sync_chunks)


def steps_include_successful_get_order(steps: list[tuple[Any, str]] | None) -> bool:
    """True if any ``get_order`` step returned parseable OMS JSON with an ``order_id`` and ok is not false."""
    for action, obs in steps or []:
        if getattr(action, "tool", "") != "get_order":
            continue
        blob = obs if isinstance(obs, str) else str(obs)
        parsed = _parse_tool_observation(blob)
        if parsed is None and "## Order" in blob:
            tail = blob.split("\n", 1)[-1] if "\n" in blob else blob
            parsed = _parse_tool_observation(tail)
        if isinstance(parsed, dict) and parsed.get("ok") is not False and parsed.get("order_id"):
            return True
    return False


def extract_tool_metadata(steps: list[tuple[Any, str]]) -> tuple[tuple[str, ...], str | None, str | None]:
    names: list[str] = []
    support_case_id: str | None = None
    return_id_created: str | None = None
    for action, obs in steps:
        tool = getattr(action, "tool", "")
        names.append(tool)
        data = _parse_tool_observation(obs)
        if not data or data.get("ok") is False:
            continue
        if tool == "create_support_case" and data.get("case_id"):
            support_case_id = str(data["case_id"])
        if tool == "create_return_request" and data.get("return_id"):
            return_id_created = str(data["return_id"])
    return tuple(names), support_case_id, return_id_created


def build_react_trace_config(
    *,
    strategy_id: str | None = None,
    session_id: str | None = None,
    retrieval_status: str | None = None,
    topic_coarse: str | None = None,
) -> dict[str, Any]:
    """RunnableConfig dict for AgentExecutor / summarizer LangSmith tags and metadata."""
    metadata: dict[str, Any] = {}
    if strategy_id:
        metadata["strategy_id"] = strategy_id
    if session_id:
        metadata["session_id"] = session_id
    if retrieval_status is not None:
        metadata["retrieval_status"] = retrieval_status
    tc = (topic_coarse or "").strip()
    if tc:
        metadata["topic_coarse"] = tc
    return {"tags": ["walle", "react_turn"], "metadata": metadata}


def build_agent_executor(
    *,
    client: WmApiClient | None = None,
    max_iterations: int = 15,
    max_execution_time: float | None = 90.0,
) -> AgentExecutor:
    bootstrap_openai_env_from_streamlit_secrets()
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError(
            "OPENAI_API_KEY is not set. Export it or set .streamlit/secrets.toml for ReAct tools mode."
        )
    wm = client or WmApiClient()
    tools = build_wm_api_tools(wm)
    model_name = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
    llm = ChatOpenAI(model=model_name, temperature=0.0, api_key=api_key)
    agent = create_react_agent(llm, tools, build_react_prompt_template())
    return AgentExecutor(
        agent=agent,
        tools=tools,
        verbose=False,
        handle_parsing_errors=(
            "Could not parse model output. Reply briefly that you could not complete the tool step "
            "and suggest the customer contact support or rephrase."
        ),
        max_iterations=max_iterations,
        max_execution_time=max_execution_time,
        # LangChain `create_react_agent` wraps a Runnable as `RunnableAgent`, whose
        # `return_stopped_response` only supports `force` (not `generate`) — see BaseSingleActionAgent.
        early_stopping_method="force",
    )


@traceable(name="walle_run_react_turn", run_type="chain")
def run_react_turn(
    *,
    user_text: str,
    system_context: str,
    conversation: list[dict[str, str]] | None = None,
    executor: AgentExecutor | None = None,
    client: WmApiClient | None = None,
    topic_coarse: str | None = None,
    strategy_id: str | None = None,
    session_id: str | None = None,
    retrieval_status: str | None = None,
    retrieval_context_block: str | None = None,
) -> dict[str, Any]:
    """Run one ReAct turn. Returns keys: output, intermediate_steps, tool_names, support_case_id, return_id_created."""
    ex = executor or build_agent_executor(client=client)
    chat_history = format_chat_history(conversation, max_messages=12)
    # Only ORD_* in the *current* user turn triggers programmatic get_order. If we scanned the full
    # user-message history, follow-ups like "cancel it" would still see an old ORD_* and re-fetch
    # status, drowning cancellation / support intents (ReAct + chat_history still carry context).
    order_ids_current = extract_order_ids_from_text(user_text)
    bare_order_id_only = is_bare_order_id_message(user_text, order_ids_current)
    payload: dict[str, str] = {
        "input": _escape_braces_for_prompt_template(user_text),
        "system_context": _escape_braces_for_prompt_template(system_context),
        "chat_history": _escape_braces_for_prompt_template(chat_history or "(none)"),
    }
    trace_cfg = build_react_trace_config(
        strategy_id=strategy_id,
        session_id=session_id,
        retrieval_status=retrieval_status,
        topic_coarse=topic_coarse,
    )
    bootstrap_openai_env_from_streamlit_secrets()
    _fastpath_api_key = os.environ.get("OPENAI_API_KEY")
    # Fast-path: pure policy/chitchat with no ORD_* anywhere — skip 15-iteration ReAct loop.
    # Guard on api_key presence so offline tests (no key) still use FakeAgentExecutor unchanged.
    no_order_id_query = (
        bool(_fastpath_api_key)
        and not order_ids_current
        and not bare_order_id_only
        and not collect_order_ids_from_user_messages(user_text, conversation)
    )
    if bare_order_id_only or no_order_id_query:
        # ReAct often burns max_iterations on parse-only loops for a lone ORD_* line + long system
        # context (runtime: iteration limit, empty intermediate_steps). Programmatic get_order +
        # summarizer already run below — skip the fragile executor for this shape.
        # no_order_id_query: pure policy/chitchat — also skip; direct LLM call follows below.
        result = {"output": "", "intermediate_steps": []}
        steps = []
    else:
        result = ex.invoke(payload, config=trace_cfg)
        steps = list(result.get("intermediate_steps") or [])
    topic_norm = (topic_coarse or "").strip().lower()
    return_intent = return_intent_in_recent_user_messages(user_text, conversation) or (
        topic_norm == "return_refund"
    )
    # Programmatic sync uses current-turn ORD_* only by default (avoids re-fetch on unrelated follow-ups).
    # When the shopper is clearly in a return/RMA thread but this line has no ORD_*, use last ORD_* from
    # prior user lines (same gate as return_intent / topic — not for generic order-status chit-chat).
    oids_for_sync: tuple[str, ...] = tuple(order_ids_current[:3]) if order_ids_current else ()
    if not oids_for_sync and (return_intent or topic_norm == "return_refund"):
        conv_ids = collect_order_ids_from_user_messages(user_text, conversation)
        if conv_ids:
            oids_for_sync = tuple(conv_ids[-3:])

    wm = client or WmApiClient()
    tools_list = list(getattr(ex, "tools", None) or ()) or build_wm_api_tools(wm)
    sync_chunks: list[str] = []
    oids_cap = oids_for_sync

    if oids_for_sync and return_intent and not intermediate_steps_used_tool(steps, "list_returns_for_order"):
        lr_tool = next((t for t in tools_list if getattr(t, "name", None) == "list_returns_for_order"), None)
        if lr_tool is not None:
            lr_parts: list[str] = []
            for oid in oids_cap:
                try:
                    ro = lr_tool.invoke({"order_id": oid})
                except Exception:
                    try:
                        ro = lr_tool.invoke(oid)
                    except Exception as exc:
                        ro = json.dumps({"ok": False, "error": f"invoke_list_returns_for_order: {type(exc).__name__}"})
                sro = ro if isinstance(ro, str) else str(ro)
                lr_parts.append(f"## Returns for {oid}\n{sro}")
            lr_block = "\n\n".join(lr_parts)
            sync_chunks.append(lr_block)
            steps.append(
                (
                    AgentAction(tool="list_returns_for_order", tool_input=",".join(oids_cap), log=""),
                    lr_block,
                )
            )

    if oids_for_sync and not intermediate_steps_used_tool(steps, "get_order"):
        get_tool = next((t for t in tools_list if getattr(t, "name", None) == "get_order"), None)
        if get_tool is not None:
            obs_chunks: list[str] = []
            for oid in oids_cap:
                try:
                    obs_one = get_tool.invoke({"order_id": oid})
                except Exception:
                    try:
                        obs_one = get_tool.invoke(oid)
                    except Exception as exc:
                        obs_one = json.dumps({"ok": False, "error": f"invoke_get_order: {type(exc).__name__}"})
                s = obs_one if isinstance(obs_one, str) else str(obs_one)
                obs_chunks.append(f"## Order {oid}\n{s}")
            obs_str = "\n\n".join(obs_chunks)
            tool_input_repr = ",".join(oids_cap)
            sync_chunks.append(obs_str)
            steps.append(
                (AgentAction(tool="get_order", tool_input=tool_input_repr, log=""), obs_str),
            )

    # Direct LLM answer for pure-policy / chitchat fast-path (no ORD_* anywhere).
    # The system_context already contains the RAG policy block + grounding rules, so
    # a single direct call is sufficient — no tool invocation or multi-step ReAct needed.
    if no_order_id_query and not sync_chunks:
        try:
            _fp_llm = ChatOpenAI(
                model=os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
                temperature=0.0,
                api_key=_fastpath_api_key,
            )
            _fp_pack = _fp_llm.invoke(
                [SystemMessage(content=system_context), HumanMessage(content=user_text)],
                config=trace_cfg,
            )
            _fp_out = (_fp_pack.content or "").strip()
            if _fp_out:
                result = {**result, "output": _fp_out}
        except Exception:
            pass  # falls through to caller's normalize_react_customer_reply → LLM_ERROR template

    react_output_before_sync = (result.get("output") or "").strip()

    if sync_chunks:
        combined = "\n\n".join(sync_chunks)
        # ReAct may have called list_returns_for_order while we only injected get_order — keep return JSON in the bundle.
        if return_intent and "## Returns for" not in combined:
            for action, obs in steps:
                if getattr(action, "tool", "") != "list_returns_for_order":
                    continue
                tin = (getattr(action, "tool_input", None) or "").strip() or "order"
                combined += "\n\n" + f"## Returns for {tin}\n{obs}"
        bootstrap_openai_env_from_streamlit_secrets()
        api_key = os.environ.get("OPENAI_API_KEY")
        forced_out = ""
        has_returns_section = "## Returns for" in combined
        policy_tail = ""
        rctx = (retrieval_context_block or "").strip()
        if rctx:
            policy_tail = (
                "\n\n## Policy grounding for this reply (same mandatory RAG as the main assistant)\n"
                + rctx
                + "\n\n"
                + POLICY_GROUNDING_RULES.strip()
            )
        elif retrieval_status is not None:
            policy_tail = (
                "\n\n## Retrieval status for this reply\n"
                f"Status: {retrieval_status}\n"
                + POLICY_GROUNDING_RULES.strip()
            )
        if api_key:
            sum_llm = ChatOpenAI(
                model=os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
                temperature=0.0,
                api_key=api_key,
            )
            if has_returns_section:
                sys_turn = (
                    "You are WALLE, Walmart customer support. Write one short, polite reply. "
                    "The bundle may include a **Returns for ORD_…** section (return records: return_id, status, reason) "
                    "and/or an **Order** section (OMS: status, items, prices). "
                    "If the customer's topic is returns or RMA, lead with **return** facts from the Returns section; "
                    "use Order JSON only as supporting context (do not ignore Returns). "
                    "Use ONLY facts present in the JSON blocks; never invent return rows, status, or refunds. "
                    "If the customer is asking to cancel or stop waiting, do not repeat order status as the whole answer—"
                    "say cancellation needs a human agent, offer a support ticket (case id), and do not claim cancelled."
                ) + policy_tail
            else:
                sys_turn = (
                    "You are WALLE, Walmart customer support. Write one short, polite reply. "
                    "Use ONLY facts present in the get_order JSON below (one or more orders); never invent "
                    "status, items, dates, or tracking. If multiple orders are shown, address each briefly or "
                    "ask which order the customer wants to focus on. "
                    "If the customer is asking to cancel, stop waiting, or no longer wants the order, do not "
                    "repeat status as the whole answer—say cancellation needs a human agent, offer to open "
                    "a support ticket (they will get a case id), and do not claim the order was cancelled."
                ) + policy_tail
            human_turn = (
                f"Recent conversation (Human/Assistant):\n{chat_history or '(none)'}\n\n"
                f"Current customer message:\n{user_text}\n\n"
                f"Tool JSON bundle:\n{combined}"
            )
            pack = sum_llm.invoke(
                [
                    SystemMessage(content=sys_turn),
                    HumanMessage(content=human_turn),
                ],
                config=trace_cfg,
            )
            forced_out = (pack.content or "").strip()
        new_out = forced_out
        if not new_out:
            # Last resort when no API key or empty LLM: surface first parseable error or a short JSON excerpt.
            if has_returns_section:
                new_out = combined[:1800].strip() or "I could not load return details right now."
            else:
                tail = sync_chunks[-1] if sync_chunks else ""
                parsed = _parse_tool_observation(tail.split("\n", 1)[-1] if "## Order" in tail else tail)
                if parsed and parsed.get("ok") is False:
                    new_out = f"I could not load that order: {parsed.get('error', 'error')}."
                elif isinstance(parsed, dict) and parsed.get("order_id"):
                    new_out = (
                        f"Order {parsed.get('order_id')} is **{parsed.get('status', 'unknown')}** "
                        f"(from our demo order system)."
                    )
                else:
                    new_out = tail[:1200] if tail else combined[:1200]
        if (
            react_output_before_sync
            and not is_react_iteration_or_time_limit_message(react_output_before_sync)
            and programmatic_sync_payloads_all_failed(sync_chunks)
        ):
            new_out = react_output_before_sync
        if isinstance(result, dict):
            result = {**result, "output": new_out}
        else:
            result = {"output": new_out}
    tool_names, support_case_id, return_id_created = extract_tool_metadata(steps)
    return {
        "output": (result.get("output") or "").strip(),
        "intermediate_steps": steps,
        "tool_names": tool_names,
        "support_case_id": support_case_id,
        "return_id_created": return_id_created,
    }
