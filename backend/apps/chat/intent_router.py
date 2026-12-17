from typing import Literal

from pydantic import BaseModel, Field

from .tools import ToolContext, ToolResult, execute_tool


class RouterIntent(BaseModel):
    intent: Literal[
        "answer_from_docs",
        "get_order_status",
        "track_order",
        "list_my_recent_orders",
        "search_products",
        "check_stock",
        "human",
    ]
    arguments: dict = Field(default_factory=dict)
    language: Literal["bn", "en", "banglish"] = "en"


INTENT_TO_TOOL = {
    "get_order_status": "get_order_status",
    "track_order": "track_order",
    "list_my_recent_orders": "list_my_recent_orders",
    "search_products": "search_products",
    "check_stock": "check_stock",
}

ROUTER_INSTRUCTION = (
    "Classify the customer's latest message into exactly one intent and extract tool "
    "arguments. Intents: answer_from_docs, get_order_status (arguments: order_ref, optional "
    "phone_last4, optional email), track_order (order_ref), list_my_recent_orders, "
    "search_products (query), check_stock (ref), human. Return only the JSON object matching "
    "the schema."
)


def route_and_execute(
    llm, messages, conversation, connector
) -> tuple[RouterIntent | None, ToolResult | None]:
    router_messages = [*messages, {"role": "user", "content": ROUTER_INSTRUCTION}]
    response = llm.chat(router_messages, json_schema=RouterIntent)
    intent = getattr(response, "parsed", None)
    if not isinstance(intent, RouterIntent):
        try:
            intent = RouterIntent.model_validate_json(response.content or "")
        except Exception:  # noqa: BLE001 - invalid JSON/schema falls back to docs answer
            return None, None
    tool_name = INTENT_TO_TOOL.get(intent.intent)
    if tool_name is None:
        return intent, None
    arguments = intent.arguments if isinstance(intent.arguments, dict) else {}
    result = execute_tool(
        tool_name, arguments, ToolContext(conversation=conversation, connector=connector)
    )
    return intent, result
