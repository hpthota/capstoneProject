# Phase 4 — retrieval on vs off

_Generated: 2026-05-02T11:26:08.399661+00:00_

Strategy: `safety_first` · temperature 0 · retrieval compares **on** (Chroma + embeddings) vs **stub off** (`RETRIEVAL_DISABLED` block via injected retriever). Both rows use ReAct + wm_api.

| # | Query (abridged) | Retrieval | Status | Sources | Response (truncated) |
|---|------------------|-----------|--------|---------|----------------------|
| 1 | Can I return a sale item? | `on` | `ok` | walmart_start_online_return.txt, walm... | I'm unable to provide specific details about returning a sale item without your order information. Generally, most items can be returned within 90 days after purchase unless exceptions apply. If you have an order ID, please provide it so I can assist you further. |
| 1 | Can I return a sale item? | `off` | `disabled` | — | I needed more time to finish checking everything for you. Please try again with a shorter question, or contact support if you need help right away. |
| 2 | How long does a refund take to process? | `on` | `ok` | walmart_marketplace_return_policy.txt | Refunds are generally processed within two business days after the return center receives the item or when the carrier scans the return package. If you have a specific order, please provide the order ID for more details. |
| 2 | How long does a refund take to process? | `off` | `disabled` | — | I needed more time to finish checking everything for you. Please try again with a shorter question, or contact support if you need help right away. |
| 3 | What is the standard return window for online purchases? | `on` | `ok` | walmart_standard_return_policy.txt, w... | Most items purchased online from Walmart can be returned within 90 days after purchase or upon receipt, unless exceptions apply. |
| 3 | What is the standard return window for online purchases? | `off` | `disabled` | — | I needed more time to finish checking everything for you. Please try again with a shorter question, or contact support if you need help right away. |
| 4 | My package says delivered but I never received it — what should I do? | `on` | `no_relevant_policy` | — | Could you please provide your order ID so I can help you check the delivery status? |
| 4 | My package says delivered but I never received it — what should I do? | `off` | `disabled` | — | Please provide your order ID so I can assist you further with the delivery status of your package. |
| 5 | Can I cancel an order after it ships? | `on` | `ok` | walmart_edit_or_cancel_order.txt | I needed more time to finish checking everything for you. Please try again with a shorter question, or contact support if you need help right away. |
| 5 | Can I cancel an order after it ships? | `off` | `disabled` | — | I needed more time to finish checking everything for you. Please try again with a shorter question, or contact support if you need help right away. |
