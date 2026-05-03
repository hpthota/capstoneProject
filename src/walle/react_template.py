"""ReAct scratchpad template and chat history formatting (thin slice from react_runner). Pipeline map: ``README.md`` in this package."""

from __future__ import annotations

from langchain_core.prompts import PromptTemplate

_REACT_TEMPLATE = """{system_context}

For tools **create_support_case** and **create_return_request**, Action Input must be one JSON object string (e.g. {{"issue": "...", "order_id": "..."}}).

Order lookup rule: If the Question or any prior **Human** line contains a token matching **ORD_** followed by digits, you **MUST** call **get_order** with that `order_id` string as **Action Input** before you state whether the order exists, its status, or its items — except for pure acknowledgement/closure turns (e.g., "ok", "yes", "no thanks", "that's all") that do not ask for order facts. For tracking or carrier questions after **get_order** succeeds, you **may** call **list_order_shipments** with the same `order_id`. Do not give a **Final Answer** about **specific** order facts (status, items, tracking) until after the relevant **Observation**(s).

Return lookup rule: If the customer is asking about **returns**, **RMA**, **eligibility**, **return status**, or **my return**, and an `ORD_…` id is in the Question or prior **Human** lines, you **MUST** call **list_returns_for_order** with that `order_id` as **Action Input** before you state return-specific facts (return ids, return status). **get_order** alone is not sufficient for those questions—you need the returns tool Observation(s). You may call **get_order** as well if line items or delivery context are needed.

If there is **no** such `ORD_[digits]` id in the Question or prior **Human** lines yet, you **may** end with **Final Answer** alone asking the customer for their order id — **do not** call **get_order** without an id. Once they provide an `ORD_…` id, follow the rule above.

Answer the following questions as best you can. You have access to the following tools:

{tools}

Use the following format:

Question: the input question you must answer
Thought: you should always think about what to do
Action: the action to take, should be one of [{tool_names}]
Action Input: the input to the action
Observation: the result of the action
... (this Thought/Action/Action Input/Observation can repeat N times)
Thought: I now know the final answer
Final Answer: the final answer to the original input question

Begin!

Prior conversation (may be empty):
{chat_history}

Question: {input}
Thought:{agent_scratchpad}"""


def build_react_prompt_template() -> PromptTemplate:
    return PromptTemplate.from_template(_REACT_TEMPLATE)


def format_chat_history(conversation: list[dict[str, str]] | None, *, max_messages: int = 12) -> str:
    """Last ``max_messages`` chat dicts (Human/Assistant labels) for ReAct / planner context."""
    if not conversation:
        return ""
    lines: list[str] = []
    for m in conversation[-max_messages:]:
        role = m.get("role", "")
        content = (m.get("content") or "").strip()
        if not content:
            continue
        label = "Human" if role == "user" else "Assistant"
        lines.append(f"{label}: {content}")
    return "\n".join(lines)


def format_chat_history_for_planner(conversation: list[dict[str, str]] | None, *, max_messages: int = 6) -> str:
    """Shorter tail for planner context."""
    return format_chat_history(conversation, max_messages=max_messages)
