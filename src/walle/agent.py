"""WALLE turn orchestration (`Agent`, `AgentResult`). See ``README.md`` in this package for ordered pipeline stages and doclinks to each module."""

from __future__ import annotations

import os
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

from . import logging_jsonl
from . import safety
from .output_validator import ValidationResult, validate_output
from .prompts import PromptStrategy, default_strategy_id, strategy_by_id
from .retrieval import PolicyRetriever
from .persistent_memory import PersistentMemoryStore
from .planner import plan_summary_for_log, run_planner
from .safety_classifier import SafetyVerdict
from .templates import TEMPLATES
from .turn_pipeline import run_policy_retrieval


@dataclass(frozen=True)
class AgentResult:
    response: str
    intent_id: str
    template_key: str
    refusal: bool
    escalation: bool
    strategy_id: str
    use_retrieval: bool
    retrieval_status: str | None
    retrieval_sources: tuple[str, ...]
    retrieval_top_score: float | None
    use_react_tools: bool = True
    tool_names_used: tuple[str, ...] = ()
    intermediate_steps_summary: str | None = None
    support_case_id: str | None = None
    return_id_created: str | None = None
    plan_summary: str | None = None
    planner_ok: bool | None = None
    memory_keys_present: dict[str, bool] | None = None
    feedback_eligible: bool = False
    error_stage: str | None = None
    error_kind: str | None = None
    wm_api_status_code: int | None = None
    # Phase 9 additions
    turn_id: str | None = None
    output_validation_passed: bool | None = None
    output_validation_summary: str | None = None


class Agent:
    """
    Safety pre-check (regex + LLM classifier), mandatory policy RAG,
    planner + memory (Phase 6), LangChain ReAct + wm_api tools (Phase 5),
    output validation (Phase 9).
    """

    def __init__(
        self,
        *,
        strategy_id: str | None = None,
        log_path: Path | None = None,
        enable_logging: bool = True,
        retriever: PolicyRetriever | None = None,
        retriever_k: int = 4,
        retrieval_score_threshold: float | None = 0.22,
        react_executor: Any | None = None,
        wm_api_client: Any | None = None,
        memory_store: PersistentMemoryStore | None = None,
        planner_completer: Any | None = None,
        safety_classifier_completer: Any | None = None,
        enable_safety_classifier: bool = True,
        enable_output_validation: bool = True,
    ) -> None:
        sid = strategy_id or default_strategy_id()
        self._strategy: PromptStrategy = strategy_by_id(sid)
        self._log_path = log_path
        self._enable_logging = enable_logging
        self._retriever: PolicyRetriever | None = retriever
        self._retriever_k = retriever_k
        self._retrieval_score_threshold = retrieval_score_threshold
        self._react_executor = react_executor
        self._wm_api_client = wm_api_client
        self._built_react_executor: Any | None = None
        self._memory_store = memory_store if memory_store is not None else PersistentMemoryStore()
        self._planner_completer = planner_completer
        self._safety_classifier_completer = safety_classifier_completer
        self._enable_safety_classifier = enable_safety_classifier
        self._enable_output_validation = enable_output_validation

    @property
    def strategy_id(self) -> str:
        return self._strategy.strategy_id

    def set_strategy(self, strategy_id: str) -> None:
        """Replace prompt strategy (Streamlit may call when sidebar changes)."""
        self._strategy = strategy_by_id(strategy_id)

    def set_retrieval_params(self, *, k: int, score_threshold: float | None) -> None:
        """Update top-k and relevance threshold without rebuilding the ReAct executor."""
        self._retriever_k = k
        self._retrieval_score_threshold = score_threshold

    def clear_session_memory(self, session_id: str | None) -> None:
        """Remove persisted allowlisted memory for a Streamlit session (e.g. Clear chat)."""
        if session_id:
            self._memory_store.delete(session_id)

    def run_turn(
        self,
        user_text: str,
        *,
        conversation: Sequence[dict[str, str]] | None = None,
        session_id: str | None = None,
    ) -> AgentResult:
        t0 = time.perf_counter()
        turn_id = uuid.uuid4().hex[:12]
        stage_latencies: dict[str, int] = {}

        # ---------------------------------------------------------------
        # Layer 1: regex precheck (fast, zero-cost)
        # ---------------------------------------------------------------
        t_safety = time.perf_counter()
        blocked = safety.precheck_user_input(user_text)
        stage_latencies["safety_regex_ms"] = int((time.perf_counter() - t_safety) * 1000)

        # ---------------------------------------------------------------
        # Layer 2: LLM safety classifier (catches obfuscated attacks)
        # ---------------------------------------------------------------
        classifier_verdict: SafetyVerdict | None = None
        if blocked is None and self._enable_safety_classifier:
            t_cls = time.perf_counter()
            _, classifier_verdict = safety.precheck_with_llm_classifier(
                user_text,
                completer=self._safety_classifier_completer,
            )
            stage_latencies["safety_classifier_ms"] = int((time.perf_counter() - t_cls) * 1000)
            # If the classifier flagged it as unsafe (and regex didn't catch it)
            if classifier_verdict and not classifier_verdict.is_safe and classifier_verdict.classifier_ok:
                blocked = "REFUSAL_POLICY_ATTACK"

        if blocked:
            result = AgentResult(
                response=TEMPLATES[blocked],
                intent_id="SAFETY_REFUSAL",
                template_key=blocked,
                refusal=True,
                escalation=False,
                strategy_id=self._strategy.strategy_id,
                use_retrieval=False,
                retrieval_status=None,
                retrieval_sources=(),
                retrieval_top_score=None,
                use_react_tools=True,
                feedback_eligible=True,
                turn_id=turn_id,
            )
            self._maybe_log(
                user_text,
                result,
                llm_called=False,
                model=None,
                session_id=session_id,
                turn_latency_ms=int((time.perf_counter() - t0) * 1000),
                react_iteration_count=0,
                turn_id=turn_id,
                stage_latencies_ms=stage_latencies,
                classifier_verdict=classifier_verdict,
            )
            return result

        # ---------------------------------------------------------------
        # RAG retrieval
        # ---------------------------------------------------------------
        t_rag = time.perf_counter()
        retrieval_bundle = run_policy_retrieval(
            user_text,
            retriever=self._retriever,
            k=self._retriever_k,
            score_threshold=self._retrieval_score_threshold,
        )
        stage_latencies["retrieval_ms"] = int((time.perf_counter() - t_rag) * 1000)

        conv_list = [dict(r) for r in conversation] if conversation else []
        return self._run_react_turn(
            user_text,
            conv_list,
            retrieval_bundle,
            session_id=session_id,
            t0=t0,
            turn_id=turn_id,
            stage_latencies=stage_latencies,
            classifier_verdict=classifier_verdict,
        )

    def _run_react_turn(
        self,
        user_text: str,
        conv_list: list[dict[str, str]],
        retrieval_bundle: Any,
        *,
        session_id: str | None = None,
        t0: float,
        turn_id: str,
        stage_latencies: dict[str, int],
        classifier_verdict: SafetyVerdict | None = None,
    ) -> AgentResult:
        from . import react_runner
        from .persistent_memory import (
            format_memory_block,
            merge_memory_slice,
            memory_keys_present as memory_keys_bitmap,
            with_tool_outcomes,
        )

        tool_grounding = (
            "\n\nTool grounding: You have tools backed by the mock customer-support API (wm_api). "
            "For order IDs, shipments, returns, catalog lookups, and support cases, call the appropriate tools "
            "and base factual claims only on tool observations (JSON). If a tool returns ok=false or an error, "
            "say so briefly; do not claim you lack API access when a successful tool response answers the question. "
            "If the user (or prior user lines in context) includes an id matching ORD_ followed by digits, call "
            "**get_order** for that id before answering about order status or existence; use **list_order_shipments** "
            "afterward when the customer asks about shipping or tracking details. "
            "If they ask about **returns**, **RMA**, **return status**, or **my return** for that order, call "
            "**list_returns_for_order** with the same `order_id`—**get_order** alone does not include return rows. "
            "If they ask about an order but have not given an ORD_ id yet, answer with **Final Answer** asking for "
            "the id without calling **get_order**. "
            "If they want to **cancel** an order, get a refund, or escalate (no self-service cancel tool), use "
            "**create_support_case** with JSON including **issue** and **order_id** when known; give the customer the **case_id**. "
            "When that tool succeeds, be empathetic and accurate: say you are an **automated assistant** (not a human) and "
            "**cannot** cancel or change payment yourself; you have **created a support ticket** for a **human agent** to "
            "handle cancellation (or refund) and they should see **case_id**; reassure them the request will be reviewed—"
            "**do not** claim the order is already cancelled or a refund completed unless the tool JSON explicitly says so. "
            "Successful **create_support_case** or **create_return_request** (with a case_id / return_id in the Observation), "
            "or a **successful get_order** Observation (order JSON with order_id), already marks the turn as complete for "
            "feedback—you do **not** need to append the WALLE_FEEDBACK_JSON footer after those outcomes."
        )
        model_name = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")

        persisted = self._memory_store.load(session_id) if session_id else None
        mem_pre = merge_memory_slice(user_text=user_text, conversation=conv_list, persisted=persisted)
        memory_block = format_memory_block(mem_pre)
        chat_tail = react_runner.format_chat_history_for_planner(conv_list, max_messages=6)

        # ---------------------------------------------------------------
        # Planner (Phase 6)
        # ---------------------------------------------------------------
        t_plan = time.perf_counter()
        plan = run_planner(
            user_text=user_text,
            memory_block=memory_block,
            chat_tail=chat_tail,
            completer=self._planner_completer,
            model=model_name,
        )
        stage_latencies["planner_ms"] = int((time.perf_counter() - t_plan) * 1000)

        # Capture planner token usage if the completer exposes it
        planner_token_dict: dict[str, int] | None = None
        if hasattr(self._planner_completer, "last_usage"):
            planner_token_dict = self._planner_completer.last_usage.to_dict()

        phase6_block = "\n\n" + memory_block + "\n\n" + plan.to_plan_block()
        system_context = (
            self._strategy.system_prompt + "\n\n" + retrieval_bundle.context_block + tool_grounding + phase6_block
        )
        plan_log = plan_summary_for_log(plan)
        mem_keys = memory_keys_bitmap(mem_pre)

        executor = self._react_executor
        if executor is None:
            if self._built_react_executor is None:
                self._built_react_executor = react_runner.build_agent_executor(client=self._wm_api_client)
            executor = self._built_react_executor

        # ---------------------------------------------------------------
        # ReAct execution (Phase 5)
        # ---------------------------------------------------------------
        t_react = time.perf_counter()
        try:
            rr = react_runner.run_react_turn(
                user_text=user_text,
                system_context=system_context,
                conversation=conv_list,
                executor=executor,
                client=self._wm_api_client,
                topic_coarse=mem_pre.topic_coarse,
                strategy_id=self._strategy.strategy_id,
                session_id=session_id,
                retrieval_status=retrieval_bundle.status,
                retrieval_context_block=retrieval_bundle.context_block,
            )
        except RuntimeError as exc:
            stage_latencies["react_ms"] = int((time.perf_counter() - t_react) * 1000)
            reply = TEMPLATES["LLM_ERROR"]
            result = AgentResult(
                response=reply,
                intent_id="LLM_ERROR",
                template_key="LLM_ERROR",
                refusal=False,
                escalation=False,
                strategy_id=self._strategy.strategy_id,
                use_retrieval=True,
                retrieval_status=retrieval_bundle.status,
                retrieval_sources=retrieval_bundle.sources,
                retrieval_top_score=retrieval_bundle.top_score,
                use_react_tools=True,
                tool_names_used=(),
                intermediate_steps_summary=None,
                support_case_id=None,
                return_id_created=None,
                plan_summary=plan_log,
                planner_ok=plan.raw_ok,
                memory_keys_present=mem_keys,
                feedback_eligible=False,
                error_stage="react",
                error_kind="runtime_error",
                turn_id=turn_id,
            )
            self._maybe_log(
                user_text,
                result,
                llm_called=False,
                model=model_name,
                llm_error_type=type(exc).__name__,
                session_id=session_id,
                turn_latency_ms=int((time.perf_counter() - t0) * 1000),
                react_iteration_count=0,
                turn_id=turn_id,
                stage_latencies_ms=stage_latencies,
                planner_token_usage=planner_token_dict,
                classifier_verdict=classifier_verdict,
            )
            return result
        except Exception as exc:
            stage_latencies["react_ms"] = int((time.perf_counter() - t_react) * 1000)
            reply = TEMPLATES["LLM_ERROR"]
            result = AgentResult(
                response=reply,
                intent_id="LLM_ERROR",
                template_key="LLM_ERROR",
                refusal=False,
                escalation=False,
                strategy_id=self._strategy.strategy_id,
                use_retrieval=True,
                retrieval_status=retrieval_bundle.status,
                retrieval_sources=retrieval_bundle.sources,
                retrieval_top_score=retrieval_bundle.top_score,
                use_react_tools=True,
                tool_names_used=(),
                intermediate_steps_summary=None,
                support_case_id=None,
                return_id_created=None,
                plan_summary=plan_log,
                planner_ok=plan.raw_ok,
                memory_keys_present=mem_keys,
                feedback_eligible=False,
                error_stage="react",
                error_kind="unexpected_exception",
                turn_id=turn_id,
            )
            self._maybe_log(
                user_text,
                result,
                llm_called=True,
                model=model_name,
                llm_error_type=type(exc).__name__,
                session_id=session_id,
                turn_latency_ms=int((time.perf_counter() - t0) * 1000),
                react_iteration_count=0,
                turn_id=turn_id,
                stage_latencies_ms=stage_latencies,
                planner_token_usage=planner_token_dict,
                classifier_verdict=classifier_verdict,
            )
            return result

        stage_latencies["react_ms"] = int((time.perf_counter() - t_react) * 1000)

        steps = rr.get("intermediate_steps") or []
        summary = react_runner.summarize_intermediate_steps(steps) if steps else None
        support_id = rr.get("support_case_id")
        return_id = rr.get("return_id_created")
        tool_names = rr.get("tool_names") or ()

        raw_reply = (rr.get("output") or "").strip()
        visible_after_footer, model_feedback_eligible = react_runner.strip_feedback_eligibility_footer(raw_reply)
        was_iteration_limit = react_runner.is_react_iteration_or_time_limit_message(visible_after_footer)
        reply = react_runner.normalize_react_customer_reply(
            visible_after_footer,
            limit_template=TEMPLATES["REACT_ITERATION_LIMIT"],
        )
        if not reply:
            reply = TEMPLATES["LLM_ERROR"]

        had_tool_transport_fail = react_runner.steps_include_wm_api_transport_failure(steps)
        had_successful_oms_or_ticket = (
            react_runner.steps_include_successful_get_order(steps)
            or bool(support_id)
            or bool(return_id)
        )
        if had_tool_transport_fail and not had_successful_oms_or_ticket:
            reply = TEMPLATES["WM_API_UNAVAILABLE"]
            was_iteration_limit = False

        deterministic_fb = bool(support_id or return_id) or react_runner.steps_include_successful_get_order(steps)
        feedback_eligible = (deterministic_fb or model_feedback_eligible) and not was_iteration_limit
        if reply == TEMPLATES["LLM_ERROR"]:
            feedback_eligible = False
        if reply == TEMPLATES["REACT_ITERATION_LIMIT"]:
            feedback_eligible = False
        if reply == TEMPLATES["WM_API_UNAVAILABLE"]:
            feedback_eligible = False
        escalation = bool(support_id)
        wm_api_status_code = react_runner.extract_latest_wm_api_status_code(steps)
        error_stage: str | None = None
        error_kind: str | None = None
        if reply == TEMPLATES["LLM_ERROR"]:
            error_stage = "react"
            error_kind = "empty_or_invalid_model_output"
        elif reply == TEMPLATES["REACT_ITERATION_LIMIT"]:
            error_stage = "react"
            error_kind = "iteration_or_time_limit"
        elif reply == TEMPLATES["WM_API_UNAVAILABLE"]:
            error_stage = "tool_transport"
            error_kind = react_runner.infer_latest_wm_api_transport_error_kind(steps) or "unreachable"
        elif wm_api_status_code is not None:
            error_stage = "tool_http"
            error_kind = "wm_api_http_error"

        # ---------------------------------------------------------------
        # Phase 9: Output validation
        # ---------------------------------------------------------------
        validation_result: ValidationResult | None = None
        if self._enable_output_validation and reply not in (
            TEMPLATES["LLM_ERROR"],
            TEMPLATES["REACT_ITERATION_LIMIT"],
            TEMPLATES["WM_API_UNAVAILABLE"],
        ):
            t_val = time.perf_counter()
            validation_result = validate_output(
                reply,
                intermediate_steps=steps,
                support_case_id=support_id,
                return_id_created=return_id,
                retrieval_status=retrieval_bundle.status,
            )
            stage_latencies["output_validation_ms"] = int((time.perf_counter() - t_val) * 1000)
            # Append disclaimer if validation found medium+ issues
            if validation_result.disclaimer_needed:
                reply += TEMPLATES["VALIDATION_DISCLAIMER"]

        mem_after = with_tool_outcomes(
            mem_pre,
            support_case_id=support_id,
            return_id_created=return_id,
        )
        if session_id:
            self._memory_store.upsert(session_id, mem_after)

        result = AgentResult(
            response=reply,
            intent_id="REACT_RESPONSE",
            template_key=self._strategy.strategy_id,
            refusal=False,
            escalation=escalation,
            strategy_id=self._strategy.strategy_id,
            use_retrieval=True,
            retrieval_status=retrieval_bundle.status,
            retrieval_sources=retrieval_bundle.sources,
            retrieval_top_score=retrieval_bundle.top_score,
            use_react_tools=True,
            tool_names_used=tuple(tool_names),
            intermediate_steps_summary=summary,
            support_case_id=support_id,
            return_id_created=return_id,
            plan_summary=plan_log,
            planner_ok=plan.raw_ok,
            memory_keys_present=mem_keys,
            feedback_eligible=feedback_eligible,
            error_stage=error_stage,
            error_kind=error_kind,
            wm_api_status_code=wm_api_status_code,
            turn_id=turn_id,
            output_validation_passed=validation_result.passed if validation_result else None,
            output_validation_summary=validation_result.summary() if validation_result else None,
        )
        iter_count = len([x for x in steps if x])
        self._maybe_log(
            user_text,
            result,
            llm_called=True,
            model=model_name,
            session_id=session_id,
            turn_latency_ms=int((time.perf_counter() - t0) * 1000),
            react_iteration_count=iter_count,
            turn_id=turn_id,
            stage_latencies_ms=stage_latencies,
            planner_token_usage=planner_token_dict,
            classifier_verdict=classifier_verdict,
            validation_result=validation_result,
        )
        return result

    def _maybe_log(
        self,
        user_text: str,
        result: AgentResult,
        *,
        llm_called: bool,
        model: str | None,
        llm_error_type: str | None = None,
        session_id: str | None = None,
        turn_latency_ms: int | None = None,
        react_iteration_count: int | None = None,
        # Phase 9 additions
        turn_id: str | None = None,
        stage_latencies_ms: dict[str, int] | None = None,
        planner_token_usage: dict[str, int] | None = None,
        classifier_verdict: SafetyVerdict | None = None,
        validation_result: ValidationResult | None = None,
    ) -> None:
        if not self._enable_logging:
            return
        record = logging_jsonl.build_log_record(
            intent_id=result.intent_id,
            template_key=result.template_key,
            user_text=user_text,
            refusal=result.refusal,
            escalation=result.escalation,
            strategy_id=result.strategy_id,
            model=model,
            llm_called=llm_called,
            use_retrieval=result.use_retrieval,
            retrieval_status=result.retrieval_status,
            retrieval_sources=list(result.retrieval_sources),
            retrieval_top_score=result.retrieval_top_score,
            llm_error_type=llm_error_type,
            use_react_tools=result.use_react_tools,
            tool_names_used=list(result.tool_names_used) if result.tool_names_used else None,
            support_case_id=result.support_case_id,
            return_id_created=result.return_id_created,
            intermediate_steps_summary=result.intermediate_steps_summary,
            session_id=session_id,
            planner_ok=result.planner_ok,
            plan_summary=result.plan_summary,
            memory_keys_present=result.memory_keys_present,
            turn_latency_ms=turn_latency_ms,
            react_iteration_count=react_iteration_count,
            feedback_eligible=result.feedback_eligible,
            error_stage=result.error_stage,
            error_kind=result.error_kind,
            wm_api_status_code=result.wm_api_status_code,
            # Phase 9 observability
            turn_id=turn_id,
            stage_latencies_ms=stage_latencies_ms,
            planner_token_usage=planner_token_usage,
            safety_classifier_verdict=(
                ("safe" if classifier_verdict.is_safe else "unsafe")
                if classifier_verdict else None
            ),
            safety_classifier_reason=(
                classifier_verdict.reason if classifier_verdict else None
            ),
            safety_classifier_latency_ms=(
                classifier_verdict.latency_ms if classifier_verdict else None
            ),
            safety_classifier_ok=(
                classifier_verdict.classifier_ok if classifier_verdict else None
            ),
            output_validation_passed=(
                validation_result.passed if validation_result else None
            ),
            output_validation_flags=(
                [f.code for f in validation_result.flags] if validation_result and validation_result.flags else None
            ),
            output_validation_summary=(
                validation_result.summary() if validation_result else None
            ),
        )
        logging_jsonl.append_jsonl(record, self._log_path)
