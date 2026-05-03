"""wm_api-backed LangChain tools. Cancel-order API is intentionally not exposed. Pipeline map: ``README.md`` in parent package."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from langchain_core.tools import tool

if TYPE_CHECKING:
    from ..wm_api_client import WmApiClient

_MAX_TOOL_BODY = 8000


def _clip_tool_text(s: str) -> str:
    """Cap tool observations entering the ReAct scratchpad (indirect prompt-injection surface)."""
    if len(s) <= _MAX_TOOL_BODY:
        return s
    return (
        s[:_MAX_TOOL_BODY]
        + "\n... [output truncated at 8000 chars: remaining data not shown, do not guess missing fields]"
    )


def build_wm_api_tools(client: WmApiClient) -> list:
    """Build all Phase 5 tools bound to ``client`` (OMS, logistics, catalog, returns, support)."""

    @tool
    def get_order(order_id: str) -> str:
        """Fetch one order with customer and line items from OMS. Use for order-specific status and items. order_id: Walmart order identifier."""
        oid = (order_id or "").strip()
        if not oid:
            return json.dumps({"ok": False, "error": "order_id is required"})
        return _clip_tool_text(client.get_json(f"/api/oms/orders/{oid}"))

    @tool
    def list_orders_for_customer(customer_id: str) -> str:
        """List order headers for a customer_id from OMS. Use when the shopper references their customer id."""
        cid = (customer_id or "").strip()
        if not cid:
            return json.dumps({"ok": False, "error": "customer_id is required"})
        return _clip_tool_text(client.get_json(f"/api/oms/customers/{cid}/orders"))

    @tool
    def list_order_shipments(order_id: str) -> str:
        """List shipments for an order from logistics. Use for tracking and carrier questions."""
        oid = (order_id or "").strip()
        if not oid:
            return json.dumps({"ok": False, "error": "order_id is required"})
        return _clip_tool_text(client.get_json(f"/api/logistics/orders/{oid}/shipments"))

    @tool
    def get_shipment_detail(shipment_id: str) -> str:
        """Get one shipment with fulfillment events. shipment_id from list_order_shipments."""
        sid = (shipment_id or "").strip()
        if not sid:
            return json.dumps({"ok": False, "error": "shipment_id is required"})
        return _clip_tool_text(client.get_json(f"/api/logistics/shipments/{sid}"))

    @tool
    def get_product(product_id: str) -> str:
        """Get product details and per-warehouse availability from catalog."""
        pid = (product_id or "").strip()
        if not pid:
            return json.dumps({"ok": False, "error": "product_id is required"})
        return _clip_tool_text(client.get_json(f"/api/catalog/products/{pid}"))

    @tool
    def list_products(filters_json: str) -> str:
        """List catalog products. filters_json is JSON with optional keys category (string) and q (name substring). Example: {} or {\"q\": \"shirt\"}."""
        raw = (filters_json or "").strip() or "{}"
        try:
            spec = json.loads(raw)
        except json.JSONDecodeError:
            return json.dumps({"ok": False, "error": "filters_json must be valid JSON object"})
        if not isinstance(spec, dict):
            return json.dumps({"ok": False, "error": "filters_json must be a JSON object"})
        params: dict[str, str] = {}
        if spec.get("category"):
            params["category"] = str(spec["category"])
        if spec.get("q"):
            params["q"] = str(spec["q"])
        return _clip_tool_text(client.get_json("/api/catalog/products", params=params if params else None))

    @tool
    def list_returns_for_order(order_id: str) -> str:
        """List return records for an order. Use for return status (not money/refund resolution)."""
        oid = (order_id or "").strip()
        if not oid:
            return json.dumps({"ok": False, "error": "order_id is required"})
        return _clip_tool_text(client.get_json(f"/api/returns/orders/{oid}/returns"))

    @tool
    def get_return(return_id: str) -> str:
        """Get one return by return_id (e.g. RET-...)."""
        rid = (return_id or "").strip()
        if not rid:
            return json.dumps({"ok": False, "error": "return_id is required"})
        return _clip_tool_text(client.get_json(f"/api/returns/{rid}"))

    @tool
    def create_return_request(input_json: str) -> str:
        """Return CREATION only: opens a return in the mock system and returns return_id. Does NOT issue a refund. input_json is JSON with keys order_id (required), reason (required), status (optional). For refund complaints use create_support_case (HITL)."""
        raw = (input_json or "").strip() or "{}"
        try:
            spec = json.loads(raw)
        except json.JSONDecodeError:
            return json.dumps({"ok": False, "error": "input_json must be valid JSON"})
        if not isinstance(spec, dict):
            return json.dumps({"ok": False, "error": "input_json must be a JSON object"})
        oid = str(spec.get("order_id", "")).strip()
        rsn = str(spec.get("reason", "")).strip()
        if not oid or not rsn:
            return json.dumps({"ok": False, "error": "order_id and reason are required in JSON"})
        body: dict[str, str] = {"order_id": oid, "reason": rsn}
        st = str(spec.get("status", "")).strip()
        if st:
            body["status"] = st
        return _clip_tool_text(client.post_json("/api/returns/", body))

    @tool
    def get_support_case(case_id: str) -> str:
        """Fetch an existing support case by case_id (e.g. CASE-...)."""
        cid = (case_id or "").strip()
        if not cid:
            return json.dumps({"ok": False, "error": "case_id is required"})
        return _clip_tool_text(client.get_json(f"/api/support/cases/{cid}"))

    @tool
    def create_support_case(input_json: str) -> str:
        """HITL / human handoff: create a support ticket for refund status, money not received, cancellation, compensation, or sensitive resolution. input_json is JSON with required key issue and optional order_id, status. Returns case_id — MUST give the customer this reference. Never claim a refund was processed. In your Final Answer after success: empathize; say you are an automated assistant not authorised to cancel yourself; a human will act on the ticket using case_id; do not claim the order is already cancelled."""
        raw = (input_json or "").strip() or "{}"
        try:
            spec = json.loads(raw)
        except json.JSONDecodeError:
            return json.dumps({"ok": False, "error": "input_json must be valid JSON"})
        if not isinstance(spec, dict):
            return json.dumps({"ok": False, "error": "input_json must be a JSON object"})
        iss = str(spec.get("issue", "")).strip()
        if not iss:
            return json.dumps({"ok": False, "error": "issue is required in JSON"})
        body: dict[str, str] = {"issue": iss}
        oid = str(spec.get("order_id", "")).strip()
        if oid:
            body["order_id"] = oid
        st = str(spec.get("status", "")).strip()
        if st:
            body["status"] = st
        return _clip_tool_text(client.post_json("/api/support/cases", body))

    return [
        get_order,
        list_orders_for_customer,
        list_order_shipments,
        get_shipment_detail,
        get_product,
        list_products,
        list_returns_for_order,
        get_return,
        create_return_request,
        get_support_case,
        create_support_case,
    ]
