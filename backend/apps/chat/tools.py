import json
import re
from dataclasses import dataclass, field

from apps.common.utils import format_bdt, mask_email, mask_phone, normalize_bd_phone

from .connectors.base import (
    BaseConnector,
    ConnectorUnavailable,
    CustomerRef,
    MappingDriftError,
    OrderInfo,
    ProductInfo,
)
from .models import Conversation, ToolCallLog
from .order_status import build_order_card, status_meta

TOOL_SCHEMAS = [
    {
        "name": "get_order_status",
        "description": (
            "Look up an order's status. The customer must provide the order number plus the "
            "last 4 digits of the phone number on the order or the email address on the order."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "order_ref": {"type": "string", "description": "Order number like ORD-2026-000012"},
                "phone_last4": {
                    "type": "string",
                    "description": "Last 4 digits of the phone on the order",
                },
                "email": {"type": "string", "description": "Email address on the order"},
            },
            "required": ["order_ref"],
        },
    },
    {
        "name": "track_order",
        "description": "Get courier, tracking number and ETA for an already verified order.",
        "parameters": {
            "type": "object",
            "properties": {"order_ref": {"type": "string"}},
            "required": ["order_ref"],
        },
    },
    {
        "name": "list_my_recent_orders",
        "description": "List recent orders for the already verified customer.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "search_products",
        "description": "Search active products by English or Bangla name.",
        "parameters": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    },
    {
        "name": "check_stock",
        "description": "Check price and stock for a product id, slug or SKU.",
        "parameters": {
            "type": "object",
            "properties": {"ref": {"type": "string"}},
            "required": ["ref"],
        },
    },
]

VERIFICATION_FAILED_MESSAGE = (
    "Verification failed. Ask the customer to re-check the order number and phone/email."
)


@dataclass
class ToolContext:
    conversation: Conversation
    connector: BaseConnector


@dataclass
class ToolResult:
    content: dict
    ui: list[dict] = field(default_factory=list)
    flags: set[str] = field(default_factory=set)


def _error(code: str) -> ToolResult:
    return ToolResult({"error": code}, [], set())


def _product_payload(info: ProductInfo) -> dict:
    return {
        "ref": info.ref,
        "name": info.name,
        "name_bn": info.name_bn,
        "price": format_bdt(info.price) if info.price is not None else None,
        "stock": info.stock,
        "in_stock": info.in_stock,
    }


def _order_summary(info: OrderInfo) -> dict:
    meta = status_meta(info.status)
    return {
        "order_ref": info.order_ref,
        "status": info.status,
        "status_label_en": meta["en"],
        "status_label_bn": meta["bn"],
        "total": format_bdt(info.total),
        "payment_status": info.payment_status,
        "items": [
            {
                "product_name": item.product_name,
                "variant_label": item.variant_label,
                "quantity": item.quantity,
                "unit_price": format_bdt(item.unit_price),
                "line_total": format_bdt(item.line_total),
            }
            for item in info.items
        ],
        "courier": info.courier_name,
        "tracking_number": info.tracking_number,
        "estimated_delivery": (
            info.estimated_delivery.isoformat() if info.estimated_delivery else None
        ),
        "placed_at": info.placed_at.isoformat() if info.placed_at else None,
        "customer_phone_masked": mask_phone(info.customer_phone) if info.customer_phone else "",
        "customer_email_masked": mask_email(info.customer_email) if info.customer_email else "",
    }


def _verification_matches(info: OrderInfo, phone_last4, email) -> bool:
    if phone_last4 not in (None, ""):
        digits = re.sub(r"\D", "", str(phone_last4))
        if len(digits) != 4:
            return False
        phone = normalize_bd_phone(info.customer_phone)
        if len(phone) >= 4 and phone[-4:] == digits:
            return True
    if email not in (None, ""):
        if (
            info.customer_email
            and str(email).strip().lower() == info.customer_email.strip().lower()
        ):
            return True
    return False


def _invalid_phone_or_email_args(arguments: dict) -> bool:
    phone_last4 = arguments.get("phone_last4")
    email = arguments.get("email")
    if phone_last4 is not None and not isinstance(phone_last4, (str, int)):
        return True
    if email is not None and not isinstance(email, str):
        return True
    return False


def _verification_form(order_ref: str) -> dict:
    return {"type": "verification_form", "order_ref": order_ref}


def _get_order_status(arguments: dict, ctx: ToolContext) -> ToolResult:
    order_ref = str(arguments.get("order_ref") or "").strip()
    if not order_ref or _invalid_phone_or_email_args(arguments):
        return _error("invalid_arguments")
    phone_last4 = arguments.get("phone_last4")
    email = arguments.get("email")
    conversation = ctx.conversation
    verified_refs = list(conversation.verified_order_refs or [])

    if order_ref in verified_refs or order_ref.upper() in verified_refs:
        info = ctx.connector.get_order(order_ref)
        if info is not None:
            return ToolResult(
                {"verified": True, **_order_summary(info)}, [build_order_card(info)], set()
            )

    if phone_last4 in (None, "") and email in (None, ""):
        return ToolResult(
            {
                "verified": False,
                "needs_verification": True,
                "message": (
                    "Ask the customer for the last 4 digits of the phone number on the order "
                    "or the email address on the order."
                ),
            },
            [{"type": "verification_form", "order_ref": order_ref}],
            set(),
        )

    info = ctx.connector.get_order(order_ref)
    if info is not None and _verification_matches(info, phone_last4, email):
        if info.order_ref not in verified_refs:
            verified_refs.append(info.order_ref)
        conversation.verified_order_refs = verified_refs
        conversation.verified_customer_phone = info.customer_phone
        conversation.verified_customer_email = info.customer_email
        conversation.save(
            update_fields=[
                "verified_order_refs",
                "verified_customer_phone",
                "verified_customer_email",
                "updated_at",
            ]
        )
        return ToolResult(
            {"verified": True, **_order_summary(info)},
            [build_order_card(info)],
            {"verified"},
        )

    conversation.failed_attempts += 1
    flags = {"verification_failed"}
    if conversation.failed_attempts >= 5:
        flags.add("lockout")
        content = {"locked_out": True, "message": "Too many failed attempts. Escalate to a human."}
    else:
        content = {"verified": False, "message": VERIFICATION_FAILED_MESSAGE}
    conversation.save(update_fields=["failed_attempts", "updated_at"])
    ui = [] if "lockout" in flags else [_verification_form(order_ref)]
    return ToolResult(content, ui, flags)


def _track_order(arguments: dict, ctx: ToolContext) -> ToolResult:
    order_ref = str(arguments.get("order_ref") or "").strip()
    if not order_ref:
        return _error("invalid_arguments")
    conversation = ctx.conversation
    if order_ref not in (conversation.verified_order_refs or []):
        return ToolResult(
            {
                "needs_verification": True,
                "message": "Verify the customer with get_order_status before tracking.",
            },
            [],
            set(),
        )
    info = ctx.connector.get_order(order_ref)
    if info is None:
        return ToolResult({"error": "order_not_found"}, [], set())
    content = {
        "order_ref": info.order_ref,
        "status": info.status,
        "status_label_en": status_meta(info.status)["en"],
        "status_label_bn": status_meta(info.status)["bn"],
        "courier": info.courier_name,
        "tracking_number": info.tracking_number,
        "estimated_delivery": (
            info.estimated_delivery.isoformat() if info.estimated_delivery else None
        ),
        "customer_phone_masked": mask_phone(info.customer_phone) if info.customer_phone else "",
        "customer_email_masked": mask_email(info.customer_email) if info.customer_email else "",
    }
    return ToolResult(content, [build_order_card(info)], set())


def _list_my_recent_orders(arguments: dict, ctx: ToolContext) -> ToolResult:
    conversation = ctx.conversation
    phone = conversation.verified_customer_phone
    email = conversation.verified_customer_email
    if not phone and not email:
        return ToolResult(
            {"needs_verification": True, "message": "Verify the customer before listing orders."},
            [],
            set(),
        )
    orders = ctx.connector.list_recent_orders(CustomerRef(phone=phone or None, email=email or None))
    summary = []
    for info in orders:
        meta = status_meta(info.status)
        summary.append(
            {
                "order_ref": info.order_ref,
                "status": info.status,
                "status_label_en": meta["en"],
                "status_label_bn": meta["bn"],
                "total": format_bdt(info.total),
                "placed_at": info.placed_at.isoformat() if info.placed_at else None,
                "courier": info.courier_name,
                "tracking_number": info.tracking_number,
            }
        )
    return ToolResult({"orders": summary}, [], set())


def _search_products(arguments: dict, ctx: ToolContext) -> ToolResult:
    query = str(arguments.get("query") or "").strip()
    if not query:
        return _error("invalid_arguments")
    products = [_product_payload(info) for info in ctx.connector.search_products(query)]
    ui = [{"type": "product_cards", "items": products}] if products else []
    return ToolResult({"products": products}, ui, set())


def _check_stock(arguments: dict, ctx: ToolContext) -> ToolResult:
    ref = str(arguments.get("ref") or "").strip()
    if not ref:
        return _error("invalid_arguments")
    info = ctx.connector.check_stock(ref)
    if info is None:
        return ToolResult({"found": False}, [], set())
    payload = _product_payload(info)
    return ToolResult(
        {"found": True, "product": payload},
        [{"type": "product_cards", "items": [payload]}],
        set(),
    )


_TOOL_HANDLERS = {
    "get_order_status": _get_order_status,
    "track_order": _track_order,
    "list_my_recent_orders": _list_my_recent_orders,
    "search_products": _search_products,
    "check_stock": _check_stock,
}


def _masked_arguments(arguments: dict) -> dict:
    masked = {}
    for key, value in arguments.items():
        if key == "email" and isinstance(value, str) and value:
            masked[key] = mask_email(value)
        elif isinstance(value, (str, int, float, bool)) or value is None:
            masked[key] = value
        else:
            masked[key] = str(value)[:100]
    return masked


def execute_tool(name: str, arguments: dict | None, ctx: ToolContext) -> ToolResult:
    args = dict(arguments) if isinstance(arguments, dict) else {}
    handler = _TOOL_HANDLERS.get(name)
    if handler is None:
        result = _error("unknown_tool")
    else:
        try:
            result = handler(args, ctx)
        except (ConnectorUnavailable, MappingDriftError):
            result = ToolResult(
                {
                    "error": "connector_unavailable",
                    "message": "The store data source is unavailable right now.",
                },
                [],
                {"connector_error"},
            )
    ToolCallLog.objects.create(
        conversation=ctx.conversation,
        tool_name=str(name)[:50],
        arguments=_masked_arguments(args),
        result_summary=json.dumps(result.content, ensure_ascii=False)[:500],
    )
    return result
